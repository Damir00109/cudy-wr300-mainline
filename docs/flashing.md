# Прошивка и восстановление Cudy WR300 v1

## 0. Подготовка и бэкап

Подключите UART роутера к ПК (3.3 В USB‑UART, `115200 8N1`, консоль `ttyS0`). Первым делом сохраните вендорские разделы:

```sh
# на работающем OpenWrt
mkdir -p /tmp/backup
for m in factory bdinfo; do
  n=$(grep "\"$m\"" /proc/mtd | cut -d: -f1)
  dd if=/dev/$n of=/tmp/backup/$m.bin
done
# а также полный дамп (8 МБ), если есть возможность:
# dd if=/dev/mtd0ro of=/tmp/backup/u-boot.bin
# ssh/scp -> ПК
```

`factory` содержит Wi‑Fi EEPROM/калибровку, `bdinfo` — MAC Ethernet. **Никогда не стирайте эти разделы.**

## 1. Прошивка ядра из работающего OpenWrt

```sh
scp images/kernel_wr300_final.uImage root@192.168.1.1:/tmp/kernel_new.uImage
ssh root@192.168.1.1 '
  mtd erase kernel &&
  mtd write /tmp/kernel_new.uImage kernel &&
  mtd verify /tmp/kernel_new.uImage kernel &&
  sync && reboot
'
```

Так прошито финальное ядро `7.3.10 #32`; U-Boot, `factory` и `bdinfo` не затрагиваются.

## 2. Прошивка из U-Boot через TFTP

На ПК поднимите TFTP‑сервер с корнем, где лежат образы; адрес ПК в сети U-Boot — `192.168.10.2`, роутер — `192.168.10.1`. Подключите Ethernet‑кабель ПК к любому LAN‑порту роутера.

При включении роутера по UART появится:

```
Hit any key to stop autoboot:  ...
```

Нажмите любую клавишу и дождитесь приглашения `=>`.

### 2.1. Только rootfs (без смены ядра)

Используйте свой собранный `ow_rootfs_custom.squashfs` (в публичном репо его нет). Размер образа в hex — в строке `Bytes transferred` после `tftpboot` (у эталонной сборки было `0x36e000`):

```text
sf probe
tftpboot 0x82000000 ow_rootfs_custom.squashfs
sf erase 0x3f0000 0x380000
sf write 0x82000000 0x3f0000 <размер_rootfs_hex>
sf erase 0x770000 0x80000
boot
```

### 2.2. Ядро + rootfs (полная переустановка)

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

Размер для `sf write` (hex-длина данных, как в `Bytes transferred`):
- ядро: `3796698` = `0x39eeda`;
- rootfs: подставьте размер своего образа (у эталонной сборки `3596288` = `0x36e000`).

При первом включении после стирания `rootfs_data` OpenWrt форматирует JFFS2 и выполняет `/etc/uci-defaults/99-wr300-dsa` — загрузка занимает ~60–70 с.

### 2.3. Автоматическая прошивка rootfs по UART

```sh
# TFTP-сервер должен отдавать ow_rootfs_custom.squashfs
python3 scripts/flash_rootfs_uart.py \
  --port /dev/ttyUSB0 \
  --image ow_rootfs_custom.squashfs --size 0x36e000 \
  --autostop
# запустите скрипт, затем передёрните питание роутера
```

## 3. Переменные U-Boot

Проверенная конфигурация:

```text
bootcmd=sf probe; sf read 0x82000000 0x50000 0x3a0000; bootm 0x82000000
bootargs=console=ttyS0,115200 root=/dev/mtdblock4 rootfstype=squashfs rootwait
serverip=192.168.10.2
ipaddr=192.168.10.1
```

В U-Boot 2026.01 для WR300 используется DTS `uboot/cudy,wr300.dts`; раздел `firmware` в DTS U-Boot оставлен как один блок `0x50000..0x7f0000`, а ядро читает свою разметку из собственного встроенного DTB (`kernel/wr300.dts`).

## 4. Восстановление

- Если ядро не загружается — остановите autoboot через UART и прошейте `kernel_wr300_final.uImage` из U-Boot/TFTP или восстановите дамп.
- Если сломалась конфигурация OpenWrt — зажмите **Reset** на ≥5 с (срабатывает после отпускания): `wr300-buttons` выполнит `factoryreset -y`, сотрёт overlay и перезагрузит роутер; дефолты из `99-wr300-dsa` восстановятся автоматически.
- Если повреждён U-Boot (`mtd0`) — потребуется внешний SPI‑программатор (например, ESP32/CH341) и заранее сохранённый дамп/собранный `u-boot-spl.bin` + `u-boot.bin.lzma`. Поэтому U-Boot не меняйте без необходимости и всегда держите дамп.
- `factory` и `bdinfo` при штатных прошивках не трогаются; если они утеряны, Wi‑Fi калибровка и MAC Ethernet не восстановятся из репозитория (личные дампы сюда не включены).

## 5. Кнопки и LED

| Действие | Результат |
|---|---|
| Reset `<1 с` (после отпускания) | `sync; reboot` |
| Reset `1–4 с` | игнорируется, лог: `reset held Ns: ignored` |
| Reset `>=5 с` (после отпускания) | `factoryreset -y`, стирание overlay, `reboot` |
| WPS `<3 с` (после отпускания) | WPS PBC на 120 с (`hostapd` → `WPS-PBC-ACTIVE`) |
| WPS `>=3 с` | игнорируется |
| Загрузка | красный LED (`oem:green:red`), затем `/etc/rc.local` → синий (`oem:green:blue`) |

Логи: `logread | grep wr300-buttons`.
