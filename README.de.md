[English](README.md) · **Deutsch**

# Ein zweites Leben für den QNAP HS-210

Ein lüfterloses NAS mit einem ARM-Kern und 512 MiB RAM als Proxmox
Backup Server? Auf unserem HS-210 haben wir einen laufenden Linux-Container
gesichert, auf einem eigenen Volume wiederhergestellt und alle fünf
erwarteten Docker-Dienste ohne Verbindung ins LAN gestartet.

Der experimentelle Port von [NASRevival](https://github.com/NASRevival)
ist für den **HS-210 mit Marvell Kirkwood 88F6282** ausgelegt. Debian 13
armel und PBS 4.2.15 laufen direkt auf der Hardware. Der ARMv5TE braucht
Soft-Float-Binärdateien. Die [DS213j](https://github.com/NASRevival/ds213j)
hat eine andere ABI, einen anderen Kernel und eine eigene Bootlogik.

| LXC mit 13,63 GiB im Root-Archiv | Dauer | Durchsatz laut PBS |
| --- | ---: | ---: |
| Sicherung im laufenden Betrieb | 28 min 57 s | 6,89 MiB/s neue Daten |
| Wiederherstellung auf PVE | 13 min 35 s | 17,26 MiB/s |
| Vollständige PBS-Prüfung | 21 min 29 s | 10,48 MiB/s entpackt |

Das komprimierte Root-Archiv übertrug 4,30 GiB. Vor dem Start verglichen
wir 222.696 Originaldateien mit dem schreibgeschützten Snapshot.
Der [Testbericht](TESTS.md) enthält Messmethode, Grenzen und einen zweiten Test.

## Einstieg

1. [Bauanleitung](BUILD.md) für PBS, Debian, Kernel und Rettungssystem
   auf einem Linux-Rechner mit Docker. Die technischen Befehle sind für
   beide Sprachen identisch.
2. [Installation und Wiederherstellung auf Deutsch](INSTALL.de.md)
   mit Verweisen auf die gemeinsamen Befehle der [englischen Anleitung](INSTALL.md).
3. Zuerst eine echte Wiederherstellung mit einem Testcontainer durchführen.

Die erste Platte enthält beide Bootbereiche und das 32-GiB-ext4-System.
Die PBS-Daten liegen auf einem Btrfs-RAID1 über beide Platten. Bei Ausfall
der ersten Platte muss der Bootweg wiederhergestellt werden.

**Vor dem Umbau** eine unabhängige Sicherung prüfen, die Originalplatten
aufbewahren und den Zugriff auf die serielle Konsole testen. Die Anleitung
verwendet zwei leere Ersatzplatten. Das native System läuft auf unserer
Hardware. Die neue Anleitung haben wir bisher auf keinem zweiten Gerät
ab Werk vollständig durchgespielt. Das dauerhafte Ändern der
U-Boot-Umgebung birgt ein Ausfallrisiko.

Die personalisierten Images enthalten eigene SSH-Hostschlüssel und werden
lokal gebaut. Es gibt kein Standardpasswort und keine automatische
Aktualisierung der angepassten PBS-Binärdateien. Nur in einem
vertrauenswürdigen Netz betreiben. Das Projekt ist unabhängig von QNAP
und Proxmox.
