#!/usr/bin/env python3
"""Check the generated board profile and built-in HS-210 driver symbols."""
import os
from pathlib import Path
import subprocess
import sys

root = Path('/board')
dt = root / 'hs210.dtb'
config = set((root / 'config-embedded').read_text().splitlines())
symbols = {line.split()[-1] for line in (root / 'obj/System.map').read_text().splitlines() if line}
def check(ok, note):
    if not ok:
        sys.exit('Failed: ' + note)
    print('OK', note)

for title, opts, functions in [
    ('Btrfs', 'BTRFS_FS BTRFS_FS_POSIX_ACL PAGE_SIZE_4KB CRYPTO_CRC32C LIBCRC32C CRYPTO_BLAKE2B CRYPTO_XXHASH CRYPTO_SHA256 ZSTD_COMPRESS ZSTD_DECOMPRESS LZO_COMPRESS LZO_DECOMPRESS ZLIB_INFLATE ZLIB_DEFLATE', 'btrfs_raid_array btrfs_map_block btrfs_open_devices crc32c zstd_compress_folios'),
    ('RTC', 'I2C_MV64XXX RTC_DRV_S35390A RTC_HCTOSYS', 'mv64xxx_i2c_probe s35390a_probe'),
    ('Ethernet', 'MVMDIO MV643XX_ETH MARVELL_PHY PHYLIB', 'mv643xx_eth_probe orion_mdio_probe marvell_drivers'),
    ('SATA', 'SATA_MV PHY_MVEBU_SATA BLK_DEV_SD SCSI CHR_DEV_SG', 'mv_platform_probe phy_mvebu_sata_probe'),
    ('Thermal', 'THERMAL KIRKWOOD_THERMAL THERMAL_HWMON HWMON', 'kirkwood_thermal_probe'),
    ('PCI and USB', 'PCI PCI_MVEBU USB_XHCI_PCI USB_EHCI_HCD_ORION USB_STORAGE USB_UAS', 'mvebu_pcie_probe xhci_pci_probe ehci_orion_drv_probe uas_probe storage_probe'),
    ('UART, PIC, watchdog', 'SERIAL_8250 SERIAL_8250_CONSOLE SERIAL_OF_PLATFORM POWER_RESET_QNAP WATCHDOG ORION_WATCHDOG', 'of_platform_serial_probe qnap_power_off_probe orion_wdt_probe'),
    ('GPIO', 'KEYBOARD_GPIO GPIO_MVEBU PINCTRL_KIRKWOOD', 'gpio_keys_probe mvebu_gpio_probe'),
    ('XOR, CESA', 'MV_XOR CRYPTO_DEV_MARVELL_CESA SRAM', 'mv_xor_probe mv_cesa_probe')
]:
    check(all(f'CONFIG_{opt}=y' in config for opt in opts.split()) and all(fn in symbols for fn in functions.split()), f'{title} built-in: {functions}')
for opt in ['MTD','MD_AUTODETECT','MMC','HIGHMEM','MODULES']:
    check(f'# CONFIG_{opt} is not set' in config, f'{opt} off')
for node, prop, value in [
    ('/ocp@f1000000/spi@10600', 'status', 'disabled'),
    ('/ocp@f1000000/mvsdio@90000', 'status', 'disabled'),
    ('/ocp@f1000000/rtc@10300', 'status', 'disabled'),
    ('/ocp@f1000000/i2c@11000/s35390a@30', 'compatible', 's35390a'),
    ('/mbus@f1000000/pcie@82000000', 'status', 'okay'),
] + [('/ocp@f1000000/' + node, 'status', 'okay') for node in 'i2c@11000 serial@12000 serial@12100 watchdog-timer@20300 ehci@50000 ethernet-controller@72000 mdio-bus@72004 sata@80000 sata-phy@82000 sata-phy@84000 thermal@10078'.split()]:
    found = subprocess.check_output(['fdtget', str(dt), node, prop], text=True).strip()
    check(found == value, f'{node} {prop}={value}')
mac = subprocess.check_output(['fdtget', '-tbx', str(dt), '/ocp@f1000000/ethernet-controller@72000/ethernet0-port@0', 'local-mac-address'], text=True)
check(bytes(int(v,16) for v in mac.split()) == bytes.fromhex(os.environ['MAC'].replace(':','')), 'board MAC')
check(Path(sys.argv[1]).stat().st_size <= 0x6000*512, 'fits a 12 MiB boot slot')
print('Static checks only. Physical device enumeration requires the target board.')
