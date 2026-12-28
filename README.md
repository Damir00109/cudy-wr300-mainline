# Cudy WR300 v1 — U-Boot 2026.01 + mainline Linux 7.3.10 + OpenWrt 25.12.7 + AmneziaWG

Прошивка для роутера **Cudy WR300 v1.0** (MediaTek MT7628NN / MT7628A, 64 МБ DDR2, 8 МБ SPI NOR `XM25QH64C`, 2.4 ГГц 802.11n, 3×LAN + 1×WAN, UART, кнопки Reset/WPS, два LED).

Проект заменяет вендорскую прошивку на:
- **U-Boot 2026.01** (mainline + минимальный DTS для WR300);
- **mainline Linux 7.3.10** (собственное ядро, LLVM/Clang 21.1.8);
- **OpenWrt 25.12.7** в роли userspace/rootfs (musl, LuCI, firewall4/nftables, dnsmasq, dropbear, hostapd);
- **AmneziaWG** (`amneziawg.ko` 3.1.20261113-02 + `amneziawg-tools` 3.1.20260812 + LuCI-протокол).

Прошивка не снимает чип и не требует пайки: обновление ядра/rootfs идёт через U-Boot TFTP или `mtd` из OpenWrt. Разделы `factory` и `bdinfo` не изменяются — из них берутся Wi‑Fi калибровка/MAC и MAC Ethernet.

> **Безопасность:** в публичном репозитории нет готового rootfs-образа и нет реальных паролей/PSK. `openwrt/files/etc/uci-defaults/99-wr300-dsa` — это шаблон с заглушками `CHANGE_ME_ROOT_HASH` и `CHANGE_ME_WIFI_PSK`; задайте свои значения перед сборкой rootfs. Ранее опубликованные дефолтные ключи заменены и удалены из истории репозитория.

## Возможности

- Загрузка: U-Boot 2026.01 (SPL + LZMA U-Boot) → наше ядро 7.3.10 → OpenWrt rootfs.
- Сеть: DSA-мост `br-lan` (`lan1..lan3`), `192.168.1.1/24`, WAN (`wan`) DHCP/DHCPv6, NAT/masquerade, flow offload. Физический WAN — порт коммутатора 0, LAN1–LAN3 — порты 1–3; порт 4 на WR300 не распаян.
- Wi‑Fi AP: 2.4 ГГц, канал 1, HT20, WPA2‑PSK; EEPROM/калибровка из `factory`, MAC из `factory`.
- MAC Ethernet из `bdinfo` (nvmem `bdinfo@0xde00`), MAC Wi‑Fi из `factory`.
- LuCI по HTTP/HTTPS, SSH (dropbear), DHCP/DNS (dnsmasq), IPv6 (odhcpd).
- AmneziaWG: модуль ядра, `awg`, `amneziawg.sh` для netifd, меню/статус в LuCI (`luci-proto-amneziawg`, русская локализация).
- Светодиоды: красный включён с раннего старта ядра, после загрузки `/etc/rc.local` гасит красный и включает синий.
- Кнопки:
  - **Reset**: короткое нажатие `<1 с` — перезагрузка; `1–4 с` — игнорируется; удержание `>=5 с` — `factoryreset -y` + перезагрузка (стирается overlay, дефолты восстанавливаются из `uci-defaults`).
  - **WPS**: нажатие `<3 с` — запуск WPS PBC (120 с) через `/etc/rc.button/wps` → `ubus call hostapd.<iface> wps_start`; `>=3 с` — игнорируется.
- Factory-reset-safe: все дефолты (LAN, Wi‑Fi, root-пароль, LED, WPS) лежат в `/etc/uci-defaults/99-wr300-dsa` внутри squashfs.

## Разметка флеш (8 МБ)

| Смещение | Размер | Раздел | Содержимое |
|---|---|---|---|
| `0x000000` | `0x030000` | `u-boot` | SPL + U-Boot 2026.01 |
| `0x030000` | `0x010000` | `u-boot-env` | переменные U-Boot (`bootcmd`, `bootargs`) |
| `0x040000` | `0x010000` | `factory` | вендорская Wi‑Fi калибровка/MAC (не трогать) |
| `0x050000` | `0x3a0000` | `kernel` | `kernel_wr300_final.uImage` (3 796 698 Б / `0x39eeda`) |
| `0x3f0000` | `0x380000` | `rootfs` | `ow_rootfs_custom.squashfs` (3 596 288 Б / `0x36e000`) |
| `0x770000` | `0x080000` | `rootfs_data` | JFFS2 overlay OpenWrt |
| `0x7f0000` | `0x010000` | `bdinfo` | вендорские данные, в т.ч. MAC Ethernet (не трогать) |

Свободно на флеше: kernel `+4 390 Б`, rootfs `+73 728 Б` (~72 КиБ), overlay ~268 КиБ.

## Что лежит в репозитории

```
images/
  kernel_wr300_final.uImage      готовое ядро (gzip uImage, встроенный DTB)
  SHA256SUMS
# Готовый rootfs (ow_rootfs_custom.squashfs) в публичный репозиторий не входит:
# он содержит дефолтные учётные данные конкретного устройства. Соберите свой rootfs
# из OpenWrt 25.12.7 + файлов из openwrt/ (см. раздел «Rootfs OpenWrt 25.12.7»).
kernel/
  wr300.dts                      DTS для ядра 7.3.10
  wr300.config                   .config ядра (проверенная конфигурация)
  patches/                       3 патча к mainline 7.3.10
uboot/
  cudy,wr300.dts                 DTS U-Boot
  wr300.config                   .config U-Boot 2026.01 (собран Clang 21.1.8)
  patches/                       патч Makefile + новый DTS
openwrt/
  files/                         наши файлы, добавленные в rootfs:
    etc/uci-defaults/99-wr300-dsa  ШАБЛОН дефолтов сети/root-пароля/Wi‑Fi/WPS (с заглушками)
    etc/rc.local                   переключение LED red → blue
    etc/init.d/wr300-buttons       procd-сервис кнопок
    usr/bin/wr300-buttons          обработчик /dev/input/event0
  packages.txt                   список пакетов rootfs (apk, 138 шт.)
  awg/                           amneziawg.ko, apk-пакеты AWG/LuCI и исходники kmod
scripts/
  build_kernel.sh                сборка ядра из исходников 7.3.10
  fix-mips-reloc.py              исправление MIPS R_MIPS_HI16/LO16 после ld.lld -r
  flash_rootfs_uart.py           автоматическая прошивка rootfs через U-Boot + UART
docs/
  flashing.md                    подробная инструкция по прошивке и восстановлению
  verification.md                что и как проверялось на железе
```

## Быстрая прошивка

> **Внимание:** перед первой прошивкой обязательно сохраните полный дамп флеша (особенно `factory` и `bdinfo`). В репозиторий личные дампы не включены.

### 1. Из работающего OpenWrt (только ядро)

```sh
scp images/kernel_wr300_final.uImage root@192.168.1.1:/tmp/kernel_new.uImage
ssh root@192.168.1.1 '
  mtd erase kernel &&
  mtd write /tmp/kernel_new.uImage kernel &&
  mtd verify /tmp/kernel_new.uImage kernel &&
  sync && reboot
'
```

### 2. Через U-Boot + TFTP (ядро и/или rootfs)

Положите образы в TFTP-корень (`192.168.10.2`), подключите UART `115200` и нажмите клавишу при `Hit any key to stop autoboot`. Для rootfs используйте свой собранный `ow_rootfs_custom.squashfs` (его размер в байтах подставьте в `sf write`):

```text
sf probe
tftpboot 0x82000000 kernel_wr300_final.uImage
sf erase 0x50000 0x3a0000
sf write 0x82000000 0x50000 0x39eeda
tftpboot 0x82000000 ow_rootfs_custom.squashfs
sf erase 0x3f0000 0x380000
sf write 0x82000000 0x3f0000 <размер_rootfs_hex>
sf erase 0x770000 0x80000
setenv bootcmd 'sf probe; sf read 0x82000000 0x50000 0x3a0000; bootm 0x82000000'
setenv bootargs 'console=ttyS0,115200 root=/dev/mtdblock4 rootfstype=squashfs rootwait'
saveenv
boot
```

При прошивке только rootfs ядро и `bootcmd` можно не менять. Подробности, ручной запуск и восстановление — в [docs/flashing.md](docs/flashing.md).

## Сборка из исходников

### Ядро 7.3.10

Нужны: `clang`/`ld.lld` 21.x, `binutils`/`make`, `mkimage` (u-boot-tools), исходники `linux-7.3.10`.

```sh
# из корня репозитория
scripts/build_kernel.sh /path/to/linux-7.3.10
```

Скрипт копирует `kernel/wr300.dts`, применяет патчи `kernel/patches/*.patch`, кладёт `kernel/wr300.config` в `.config`, собирает `ARCH=mips LLVM=1` и упаковывает `uImage`:

```sh
mkimage -A mips -O linux -T kernel -C gzip -a 0x80000000 -e 0x80000000 \
  -n "WR300 mainline 7.3.10 OpenWrt" -d arch/mips/boot/compressed/vmlinux.bin.z kernel_wr300_final.uImage
```

Ключевые патчи:
1. `0001-mips-ralink-add-wr300-dtb.patch` — поддержка WR300 в DTS (разметка флеша, nvmem MAC, Wi‑Fi EEPROM, LED, кнопки, корректное соответствие портов: `wan` = port 0, `lan1..lan3` = ports 1–3).
2. `0002-net-mediatek-reset-tx-ring-cpu_idx.patch` — исправление `mtk_eth_soc.c`: сброс `tx_ring.cpu_idx = 0` в `mtk_tx_alloc()`. Без этого после stop/open (DSA setup) TX completions зависали → NETDEV WATCHDOG timeout.
3. `0003-net-add-AMNEZIAWG_DEPS.patch` — `CONFIG_AMNEZIAWG_DEPS` (UDP tunnel + crypto libs для внешнего модуля AWG).

### AmneziaWG

- Модуль: `openwrt/awg/amneziawg.ko` (собран из `openwrt/awg/amneziawg-kmod/` против ядра 7.3.10, GPL-2.0, `vermagic: 7.3.10 mod_unload MIPS32_R2 32BIT`).
- **Важно для сборки модуля (MIPS32, REL):** в `ld.lld -r` из LLVM/Clang 21.1.8 есть ошибка переноса carry в паре `R_MIPS_HI16`/`R_MIPS_LO16` для section-relative адресов, пересекающих границу `0x8000`. В модуле AmneziaWG таких пар около 17; без исправления загрузчик модуля получает адреса локальных функций на 64 КиБ меньше, и при первом handshake/data-пакете роутер зависает до watchdog-перезагрузки. После сборки обязательно выполните:
  ```sh
  python3 scripts/fix-mips-reloc.py /path/to/amneziawg.ko
  ```
  Скрипт находит пары HI16/LO16, у которых вычисленный адрес выходит за пределы секции, и увеличивает HI16 на 1. Модуль `openwrt/awg/amneziawg.ko` в репозитории уже исправлен (размер 129260 Б без strip-debug; установленный на роутере stripped — 128084 Б).
- Автозагрузка: `/etc/modules.d/amneziawg`.
- Пакеты: `amneziawg-tools` 3.1.20260812 (`awg`, `amneziawg_watchdog`, `/lib/netifd/proto/amneziawg.sh`), `luci-proto-amneziawg`, `luci-i18n-amneziawg-ru` (OpenWrt 25.12.7, mipsel_24kc).
- По умолчанию тоннель не настроен; в LuCI: **Network → Interfaces → Add new interface → Protocol «AmneziaWG VPN»**, затем добавить firewall-зону (masquerade + MSS clamping) и forwarding `lan → awg`.

### Rootfs OpenWrt 25.12.7

Основа — OpenWrt 25.12.7, target `ramips/mt76x8`, 138 пакетов (см. `openwrt/packages.txt`), собранные в squashfs-XZ с блоками 1 МиБ (`mksquashfs ... -comp xz -b 1048576 -all-root`). Поверх стандартного rootfs:

1. Добавлены файлы из `openwrt/files/` (сеть/дефолты, LED, кнопки). **Перед сборкой замените в `99-wr300-dsa` заглушки** `CHANGE_ME_ROOT_HASH` (например, `openssl passwd -1 -salt <salt> <password>`) и `CHANGE_ME_WIFI_PSK` на свои значения.
2. `/etc/modules.d/amneziawg`, `/lib/modules/7.3.10/amneziawg.ko`, `awg`, `amneziawg_watchdog`, `/lib/netifd/proto/amneziawg.sh`, LuCI-ресурсы AWG.
3. `wpad-basic-mbedtls` заменён на полный `wpad-mbedtls` 2025.08.26~ca266cc2-r11 (та же версия, но с поддержкой WPS): в `wpad-basic-mbedtls` WPS вырезан.
4. В `wireless.default_radio0` добавлен `wps_pushbutton=1` (в `99-wr300-dsa`).

## Доступы по умолчанию

- LAN: `192.168.1.1/24`, DHCP на роутере.
- SSH: пользователь `root`, пароль задаётся вами в `99-wr300-dsa` при сборке rootfs.
- LuCI: `http://192.168.1.1` / `https://192.168.1.1`.
- Wi‑Fi: SSID `Cudy-31E0` (как на наклейке), WPA2‑PSK задаётся вами в `99-wr300-dsa`, канал 1, HT20, только зона `lan`.
- **Не используйте слабые/опубликованные пароли**; задайте уникальные root-пароль и Wi‑Fi ключ.

## Известные особенности

- Первая загрузка с чистой `rootfs_data` занимает ~60–70 с (JFFS2 + uci-defaults), последующие ~50–60 с.
- U-Boot в репозитории не бинарником: его перепрошивка без внешнего программатора/бэкапа рискованна. В `uboot/` лежат DTS, конфиг и патч для сборки.
- `rootfs` в DTS помечен `read-only`, поэтому `mtd write rootfs` из OpenWrt не используется — rootfs обновляется из U-Boot или через `sysupgrade`-совместимые механизмы; ядро — через `mtd`.
- Публичный репозиторий не содержит готового rootfs-образа и реальных учётных данных; в истории оставлена только очищенная версия (старые дефолтные ключи заменены и более не используются).
- Пакет `wpad-basic-mbedtls` в apk-базе остаётся записанным как установленный, хотя бинарник заменён на `wpad-mbedtls`.

## Проверка на железе

Подробный чек-лист — в [docs/verification.md](docs/verification.md). Кратко проверено:

- загрузка U-Boot 2026.01 → ядро `7.3.10 #32` → OpenWrt 25.12.7;
- Wi‑Fi AP `Cudy-31E0`, WPA2-PSK, канал 1, HT20, доступ в LAN/SSH/LuCI (локальные ключи в репозиторий не входят);
- AmneziaWG: модуль загружен, `awg --version`, тестовый `proto=amneziawg` интерфейс, `ubus`/LuCI `getDiagnostics` → `module_loaded: yes`;
- AmneziaWG (боевой туннель): WAN роутера подключён к ПК (`192.168.10.2/24`, NAT/policy routing через Wi‑Fi ПК), роутер `192.168.10.3/24`; handshake с сервером проходит, `ping 1.1.1.1`, DNS и HTTP через туннель работают; после перезагрузки туннель поднимается автоматически, время синхронизируется по NTP через WAN-маршруты до NTP-серверов;
- LED: красный при старте → синий после загрузки;
- кнопка WPS: физическое нажатие → `WPS-PBC-ACTIVE`;
- кнопка Reset: удержание ~5–6 с → `reset held 5s: factory reset` → стирание overlay → перезагрузка → автоматическое восстановление дефолтов;
- локальный rootfs в `mtd4` на роутере совпадает с локально собранным образом (в публичный репозиторий образ не входит).

## Лицензии

- Ядро, U-Boot, OpenWrt и AmneziaWG распространяются под GPL-2.0 и другими свободными лицензиями; этот репозиторий использует **GPL-2.0** (`LICENSE`).
- Исходники upstream: Linux 7.3.10, U-Boot 2026.01, OpenWrt 25.12.7, AmneziaWG (`amneziawg-linux-kernel-module` 3.1.20261113-02).
