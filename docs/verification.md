# Результаты проверки на железе

Устройство: Cudy WR300 v1.0, MT7628A, 64 МБ DDR2, 8 МБ SPI NOR `XM25QH64C`.
Проверки выполнялись после прошивки U-Boot 2026.01, ядра 7.3.10 #32 и rootfs OpenWrt 25.12.7, включая полный цикл factory reset.

## Загрузка и система

| Проверка | Результат |
|---|---|
| U-Boot | `U-Boot SPL 2026.01`, `U-Boot 2026.01`, `Model: Cudy WR300 v1`, `DRAM: 64 MiB` |
| Ядро | `Linux version 7.3.10 ... #32 Sun Dec 27 12:29:23 MSK 2026` |
| Rootfs | OpenWrt 25.12.7 (apk), 138 пакетов |
| Разметка | `mtd0..mtd6`: u-boot, u-boot-env, factory, kernel 0x3a0000, rootfs 0x380000, rootfs_data 0x80000, bdinfo |
| Свободное место | kernel +4 390 Б, rootfs +73 728 Б, overlay ~268 КиБ |

## Сеть и Wi‑Fi

| Проверка | Результат |
|---|---|
| LAN | `br-lan` = `lan1..lan3`, `192.168.1.1/24` (DSA) |
| WAN | `wan` = физический WAN-порт (switch port 0), DHCP/DHCPv6, NAT masquerade (firewall4/nftables) |
| Порты | switch port 0 = WAN, ports 1–3 = LAN1–LAN3, port 4 не распаян |
| Wi‑Fi AP | `phy0-ap0`, ESSID `Cudy-31E0`, WPA2‑PSK (CCMP), ch1 2.412 GHz, HT20 |
| Wi‑Fi данные | EEPROM/MAC из `factory`, MAC Ethernet из `bdinfo@0xde00` |
| SSH/LuCI | root SSH по LAN и Wi‑Fi, LuCI HTTP/HTTPS |
| Изоляция | Wi‑Fi только в зоне `lan`/`br-lan`, из WAN недоступен |

## AmneziaWG

| Проверка | Результат |
|---|---|
| Модуль | `amneziawg 86016 0` в `lsmod`, автозагрузка `/etc/modules.d/amneziawg` |
| Утилиты | `awg` 3.1.20260812, `amneziawg-tools apk` |
| netifd/LuCI | `proto=amneziawg`, `luci-proto-amneziawg`, русская локализация |
| Тестовый интерфейс | поднимался `proto=amneziawg`; ubus `getDiagnostics` → `module_loaded: yes` |
| Боевой туннель | handshake с сервером AmneziaWG проходит; `ping 1.1.1.1` (0% потерь, ~33–43 мс), DNS и HTTP через туннель работают |
| После перезагрузки | WAN `192.168.10.3/24` поднимается с принудительным 100/full, NTP синхронизирует время через WAN-маршруты, AmneziaWG переподключается автоматически, `ping 1.1.1.1` работает |
| MIPS relocations | модуль собран LLVM 21.1.8; после `ld.lld -r` исправлены 17 пар `R_MIPS_HI16`/`R_MIPS_LO16` скриптом `scripts/fix-mips-reloc.py` (иначе watchdog-перезагрузка на первом handshake/data-пакете) |

## LED

| Момент | Состояние |
|---|---|
| Ранний старт ядра | красный `oem:green:red` = 1, синий = 0 (`default-state="on"` в DTS) |
| После загрузки (`/etc/rc.local`) | красный = 0, синий = 1 |

## Кнопки (физическое нажатие)

| Действие | Лог/результат |
|---|---|
| WPS ~1 с | `wr300-buttons: wps button press: starting WPS PBC` → `hostapd: WPS-PBC-ACTIVE` → `ubus wps_status: pbc_status=Active` |
| Reset ~5–6 с | `wr300-buttons: reset held 5s: factory reset` → `factoryreset: /dev/mtdblock5 is mounted as /overlay, only erasing files` → `reboot: Restarting system` |
| После factory reset | Автоматически восстановлены: Wi‑Fi `Cudy-31E0` + WPA2‑PSK из локальной сборки + `wps_pushbutton=1`, root-пароль из локальной сборки, LAN `192.168.1.1`, LED red→blue, AWG загружен, демон кнопок запущен и держит `/dev/input/event0` |
| Демон кнопок | `/usr/bin/wr300-buttons` (procd, S30), fd 3 → `/dev/input/event0` |
| WPS в hostapd | `wps_state=2`, `config_methods=push_button` |

## Целостность образов

```text
kernel_wr300_final.uImage   3796698 B  0x39eeda  md5 f90ed129a5cce3f5c17b44d48d5c459d
```

Готовый rootfs-образ в публичный репозиторий не входит (содержит учётные данные устройства). На роутере проверялось совпадение md5 раздела `mtd4` с локально собранным образом.
После factory reset overlay чистый, `/etc/uci-defaults` пуст (скрипт `99-wr300-dsa` выполнен и удалён).

## Порты Ethernet

| Проверка | Результат |
|---|---|
| Физический WAN | определяется как `wan` (switch port 0), получает DHCP от верхнего роутера |
| LAN1–LAN3 | `lan1..lan3` в составе `br-lan`, статический `192.168.1.1/24` |
| Порт 4 | на WR300 не распаян, в DTS не описан |

## Известные ограничения

- Публичный репозиторий не содержит дефолтных Wi‑Fi PSK и root-пароля; задайте свои значения в `99-wr300-dsa` перед сборкой rootfs.
- `wpad-basic-mbedtls` в базе apk числится установленным, но бинарник `/usr/sbin/wpad` заменён на полный `wpad-mbedtls` (для WPS).
- Первая загрузка после стирания `rootfs_data` ~60–70 с.
- Скорость Wi‑Fi ограничена аппаратом: MT7628 2.4 ГГц 802.11n (HT20/HT40), один диапазон.
