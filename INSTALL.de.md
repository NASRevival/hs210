[Deutsch](README.de.md) · [English with commands](INSTALL.md)

# Debian und PBS auf dem HS-210 installieren

Diese Anleitung richtet sich an erfahrene Linux-Anwender und
Installationsagenten mit autorisiertem Root-Zugriff. Die verlinkten
Befehlsblöcke sind für beide Sprachen identisch. Zuerst den gesamten
Ablauf einschließlich Wiederherstellung lesen.

**Nur für den QNAP HS-210 mit Marvell Kirkwood 88F6282 und 512 MiB RAM.**
Das Beispiel verwendet zwei leere 2-TB-Ersatzplatten mit 512 Byte pro
logischem Sektor. Die Partitionierung löscht die ausgewählten Platten.
Die beiden Originalplatten beschriften, als Paar aufbewahren und beim
Einrichten der neuen Datenträger abgesteckt lassen.

Auf unserem Testgerät lief Debian direkt auf dem NAS. Die Umstellung
erfolgte dort in mehreren Schritten. Für den Nachbau haben wir das
Layout vereinheitlicht und beide Kernel in einen reservierten Bereich
vor der Systempartition gelegt. Die neue Anordnung wurde mit
Festplattenabbildern getestet. Die vollständige Neuinstallation auf
einem zweiten Gerät und die Befehle der jeweiligen U-Boot-Version
müssen am Gerät geprüft werden.

## 1. Material und Zugang sichern

* Modell, MAC-Adresse, Plattenseriennummern, Einschübe und unabhängige
  Sicherung kontrollieren. Für stabile Stromversorgung sorgen.
* Die serielle Konsole am HS-210 über CN5 mit einem 3,3-V-TTL-Adapter
  vorbereiten. Pinbelegung prüfen. Nur GND, RX und TX bei ausgeschaltetem
  Gerät verbinden. VCC bleibt frei. 115200 Baud, 8N1. UART1 steuert den
  Mikrocontroller und bleibt unangetastet.
* Die automatische Startsequenz anhalten. Die Ausgabe von `printenv`,
  den vollständigen ursprünglichen `bootcmd` und die unterstützten
  Befehle privat archivieren. Erst weitermachen, wenn der originale
  Startweg wieder funktioniert. SSH allein hilft bei einem defekten
  Bootloader nicht.
* Mit geprüftem SSH-Hostschlüssel als UID 0 in QTS anmelden. Die
  Flash-Bereiche anhand von `/proc/mtd` bestimmen, zweimal lesen,
  Größen und Bytes vergleichen. Die Abbilder können Geheimnisse
  enthalten. Verschlüsselt außerhalb des NAS aufbewahren.

[Bestandsaufnahme, MTD-Kopien und serieller Zugang](INSTALL.md#1-inventory-backup-and-recovery-access)

## 2. Die drei Komponenten bauen

Die [Befehle der Bauanleitung](BUILD.md) auf einem Linux-Rechner mit
x86-64, Docker und Git in derselben Bash-Sitzung ausführen. Im privaten
Arbeitsverzeichnis bleiben der eigene SSH-Schlüssel, die beiden neuen
Dateisystem-UUIDs, die drei Hostschlüssel und alle Images. Nur den
öffentlichen Ed25519-Schlüssel an die Build-Skripte übergeben.

1. Die drei Git-Repos nebeneinander auschecken. Die festgelegten Commits
   stellen das ARMv5TE-Profil ohne Hardware-Gleitkomma bereit.
2. Mit `pbs/build` die PBS-Binärdateien und die Weboberfläche erzeugen.
   Das Ergebnis zusammen mit der Btrfs-UUID an `debian/build` übergeben.
   `debian/test` muss einen schreibenden Root-Login in QEMU bestätigen.
3. Das Kernel-Werkzeug bauen und den Selbsttest ausführen. Danach ein
   reines Rettungssystem und ein separates Autoboot-Image für die
   ext4-UUID erzeugen. Beide mit `install/slots.py pack` prüfen und auf
   je 12 MiB auffüllen. Das Selbsttest-Image gehört niemals auf das NAS.

Standardmäßig kommt die Adresse per DHCP. Für ein Netz ohne DHCP
sowohl die [Debian-Konfiguration](debian/README.md) als auch den
[Fallback beider Kernel](kernel/README.md) festlegen. Der optionale
Power-Befehl und Wake-on-LAN sind keine garantierte Fernrettung.

## 3. Ersatzplatten vorbereiten

[Platten eindeutig identifizieren und partitionieren](INSTALL.md#2-prepare-the-replacement-disks)

Nur ganze Geräte mit geprüften Seriennummern unter `/dev/disk/by-id/`
verwenden. Vor beiden Schreibschritten die Vorschau kontrollieren und
für die konkreten Platten eine Löschfreigabe einholen. Bei Mounts,
Swap, Signaturen, unklarer Zuordnung oder einem abweichenden Sektorformat
abbrechen. Die Platten müssen bei direktem SATA-Anschluss das gleiche
Sektorformat wie am Adapter melden.

Auf der ersten Platte sind 2 GiB für MBR und Bootbereiche reserviert.
Partition 3 enthält Debian auf 32 GiB ext4. Partition 4 und die dritte
Partition der zweiten Platte bilden das Btrfs-RAID1 für PBS. Die
Partitionen 1 und 2 bleiben frei. Beide Datenpartitionen beginnen bei
34 GiB. Nur die PBS-Daten sind gespiegelt.

[Debian einrichten und die Bootbereiche zurücklesen](INSTALL.md#3-stage-debian-and-verify-boot-sectors)

Das Skript `install/stage-root` kontrolliert die UUIDs und den Root-Zugang,
schützt den leeren PBS-Mountpunkt und schreibt die Startmarkierung
zuletzt. Bei einem Fehler keine Markierung von Hand erzwingen.
Beide Bootbereiche nach dem Schreiben vollständig mit den privaten
Dateien vergleichen. Die gezeigten Adressen gelten nur für dieses
neue Layout.

## 4. Beide Startwege ohne Speichern ausprobieren

[U-Boot-Befehle und SSH-Prüfungen](INSTALL.md#4-trial-boot-over-the-serial-console)

Die erste Platte in Einschub 1 einsetzen. Den Countdown an der seriellen
Konsole unterbrechen. Die Befehle einzeln prüfen. Bei einem Lesefehler,
falscher Sektorzahl oder ungültiger CRC niemals aus dem RAM starten.
Zuerst den Rettungsslot laden. Erst nach `rescue ROOT_WRITE_OK` sauber
neu starten und den normalen Slot prüfen. Ein gültiger Start endet mit
`native ROOT_WRITE_OK`. Der Rettungsmodus im normalen Kernel verwendet
seinen eigenen Schlüssel aus `auto/known_hosts`. Bei einem abweichenden
Hostschlüssel immer erst den Startmodus und die Identität klären.

[Spiegel und PBS kontrollieren](INSTALL.md#5-verify-the-mirror-and-pbs-before-saving-anything)

Beide Platten und RAID1 für Daten, Metadaten und System prüfen. Uhrzeit,
SMART, Dienste und Fehlerzähler kontrollieren. Den Datastore einmalig auf
dem eingehängten Spiegel anlegen. Für die Weboberfläche über Port 8007
mit `passwd root` in der geprüften Debian-Sitzung ein eigenes Passwort
vergeben. Vor der Anmeldung als `root@pam` den TLS-Fingerabdruck
vergleichen. SSH bleibt auf Schlüssel beschränkt.

## 5. Dauerhaft starten und im Fehlerfall zurückkehren

[Bootumgebung und Wiederherstellung](INSTALL.md#6-persistence-and-recovery)

Zuerst nur im RAM testen. Das dauerhafte Speichern mit `saveenv` ändert
den Flash und erfordert eine gesonderte Freigabe. Die Originalwerte
aufbewahren. Bei Beschädigung des normalen Slots über die serielle
Konsole das Rettungssystem starten. Bei Ausfall der ersten Platte
den Bootweg separat wiederherstellen und die überlebende Datenplatte
unverändert lassen. Für QTS ausschließlich die Originalplatten in der
richtigen Reihenfolge mit der ursprünglichen Bootkonfiguration nutzen.
Keinen QTS-Einrichtungsassistenten über die neuen Platten laufen lassen.

Zum Abschluss ein [Testbackup wiederherstellen](TESTS.md), Daten und
Dienste prüfen und temporäre Zugänge wieder entziehen.
