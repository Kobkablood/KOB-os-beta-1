# KOBos 1.1 Theme Update

Своя система на Linux с рабочим столом из стекла. Один и тот же KOBos на трёх основах.

- Сайт, видео и демо в браузере: https://kobos-download.pages.dev
- Скачать ISO: [последний релиз](https://github.com/Kobkablood/KOB-os-beta-1/releases/latest)
- Темы: [скачать](themes)

| Файл | Основа | Кому подойдёт |
|---|---|---|
| `kobos-1.1-debian-amd64.iso` | Debian 13 | Самая спокойная, редко меняется |
| `kobos-1.1-ubuntu-amd64.iso` | Ubuntu 26.04 | Свежее ядро и драйверы |
| `kobos-1.1-arch-amd64.iso` | Arch Linux | Всё самое новое |

Нужен компьютер x86_64 (не Mac на M1 и новее), 4 ГБ памяти, флешка от 8 ГБ.

## Попробовать в VirtualBox
Новая машина: Linux 64-bit, 4 ГБ памяти, 2-4 процессора, диск 30 ГБ, видеопамять 128 МБ. В «Носители» выбрать ISO и включить.

## Запустить с флешки
1. Скопируйте с флешки свои файлы: **она сотрётся целиком**.
2. balenaEtcher: выбрать ISO, выбрать флешку, Flash.
3. Выключите в BIOS **Secure Boot**. Если на Windows включён BitLocker, сначала сохраните его ключ восстановления.
4. Перезагрузите, откройте меню загрузки (F12, F11, F8 или Esc) и выберите флешку.

С флешки система работает без пароля и не меняет компьютер. Созданные файлы после выключения пропадут. Если система спросит, логин `kobos`, пароль `live`.

## Установить на диск
Значок «Установить KOBos» на рабочем столе.

**Выбранный диск стирается целиком, вместе с Windows и всеми файлами.** Поставить рядом с Windows на тот же диск нельзя. Сначала попробуйте на пустом диске в VirtualBox.

## Обновить без переустановки
Файлы, программы, пароли и настройки остаются.

**С KOBos 1.1 и новее:** «Системные настройки», «Обновление», кнопка «Обновить».

**С KOBos 1** (там этой кнопки ещё нет, это нужно сделать один раз):
1. Скачайте [`kobos-install.sh`](https://github.com/Kobkablood/KOB-os-beta-1/raw/main/kobos-install.sh).
2. В «Файлах» нажмите на него правой кнопкой, «Запустить в терминале», и введите пароль (буквы при вводе не видны).
3. Когда появится «Готово!», перезагрузите компьютер.

## Если что-то не так
- Чёрный экран: в меню загрузки выберите «KOBos: safe graphics».
- Окна мерцают в VirtualBox: Настройки, «Окна», вид «Простой».
- Установка не удалась: подробности в `/var/log/kobos-setup.log`.
- Нашли ошибку: [напишите сюда](https://github.com/Kobkablood/KOB-os-beta-1/issues).

## Собрать ISO самому
На Ubuntu или Debian, свободно 40 ГБ:

    sudo bash kobos-iso.sh debian      # или ubuntu, arch, all

Готовые файлы появятся в папке `kobos-iso`. То же самое делает GitHub: вкладка Actions, «KOBos ISO».

`kobos-build.sh` это старая сборка Beta 1.

## In English
KOBos 1.1 is a Linux desktop with a glass look, built on Debian 13, Ubuntu 26.04 or Arch Linux. Write the ISO to a USB stick with balenaEtcher, turn off Secure Boot and boot from it. The installer **erases the whole selected disk**.
