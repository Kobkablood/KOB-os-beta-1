#!/usr/bin/env python3
"""Проверка образа KOBos в QEMU: живая система, установка на пустой диск, запуск с диска.
   python3 tests/vm.py <iso> <папка для снимков>
   python3 tests/vm.py <iso старой версии> <папка> kobos-install.sh     ставит старую, обновляет и сверяет, что ничего не пропало"""
import json, os, re, socket, subprocess, sys, time
ISO, OUT = sys.argv[1], sys.argv[2]; NEW = sys.argv[3] if len(sys.argv) > 3 else None; os.makedirs(OUT, exist_ok=True)
LOGIN, PASS = 'tester', 'kobos12345'
CODE, VARS = '/usr/share/OVMF/OVMF_CODE_4M.fd', '/usr/share/OVMF/OVMF_VARS_4M.fd'
KEYS = {' ': 'spc', '/': 'slash', '-': 'minus', '.': 'dot', '\n': 'ret', '|': 'shift-backslash', '_': 'shift-minus', ';': 'semicolon'}

INFO = r'''
echo "OS: $(. /etc/os-release; echo $PRETTY_NAME)"; echo "KERNEL: $(uname -r)"; echo "ROOT: $(findmnt -no SOURCE,FSTYPE /)"
echo "FAILED: $(systemctl --failed --no-legend --plain | cut -d' ' -f1 | tr '\n' ' ')"
echo "NET: $(nmcli -t -f DEVICE,STATE dev | tr '\n' ' ')"
if curl -fsS -m 20 -o /dev/null https://deb.debian.org/; then echo "INTERNET: ok"; else echo "INTERNET: no"; fi
for p in lightdm xfwm4 kobos-dock pipewire; do if pgrep -f $p >/dev/null; then echo "RUN $p: yes"; else echo "RUN $p: no"; fi; done
echo "USERS: $(awk -F: '$3>=1000&&$3<60000{print $1}' /etc/passwd | tr '\n' ' ')"
echo "DISK: $(df -h --output=used,avail / | tail -1)"
for c in kobos-settings kobos-launchpad kobos-app brave-browser firefox-esr firefox libreoffice gimp steam; do command -v $c >/dev/null && printf 'HAS %s\n' $c; done
'''
LIVE = '#!/bin/sh\nexec >/dev/ttyS0 2>&1\necho; echo KTEST-LIVE\n' + INFO + rf'''
printf '%s\n' /dev/vda {LOGIN} "Test User" {PASS} kobos ru_RU.UTF-8 Europe/Berlin us,ru | /usr/local/bin/kobos-setup-disk | grep -v ' copy$'
tail -5 /var/log/kobos-setup.log; echo KTEST-END; sync
exit
'''
THEME = rf'''
P=$(pgrep -u {LOGIN} -f /usr/local/bin/kobos-dock | head -1); E=$(tr '\0' '\n' < /proc/$P/environ | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XAUTHORITY|XDG_RUNTIME_DIR|LANG)=')
curl -fsSL --retry 6 --retry-delay 10 -m 60 -o /tmp/theme.zip https://github.com/Kobkablood/KOB-os-beta-1/raw/main/themes/new-year.zip; chmod 644 /tmp/theme.zip
(setsid sudo -u {LOGIN} env $E kobos-theme --add /tmp/theme.zip >/dev/null 2>&1 &) ; sleep 12
if pgrep -f /usr/local/bin/kobos-theme >/dev/null; then echo "THEME: yes"; else echo "THEME: no"; fi
'''
# живые обои: включаем, пока на экране рабочий стол, и смотрим, меняются ли кадры, прозрачен ли стол и двигается ли свой GIF
WALL = rf'''
U=$(id -u {LOGIN}); W="sudo -u {LOGIN} env $E"; F=/run/user/$U/kobos-live.frame
moves() {{ a=$(sha256sum < $F); sleep 4; b=$(sha256sum < $F); if [ -s $F ] && [ "$a" != "$b" ]; then echo yes; else echo no; fi; }}
python3 -c 'from PIL import Image as I
f=[I.new("RGB",(320,180),(i*25,60,250-i*25)) for i in range(10)]; f[0].save("/tmp/t.gif",save_all=True,append_images=f[1:],duration=120,loop=0)' 2>/dev/null || convert -delay 12 -size 320x180 xc:red xc:blue xc:green -loop 0 /tmp/t.gif || magick -delay 12 -size 320x180 xc:red xc:blue xc:green -loop 0 /tmp/t.gif; chmod 644 /tmp/t.gif
(sleep 3; V=$(ps -C Xorg -o tty= | head -1 | tr -dc 0-9); echo "XVT: $V"; [ -n "$V" ] && chvt $V          # рабочий стол не на всех основах на 7-й консоли
 sleep 20; pkill -f kobos-settings; pkill -f kobos-welcome          # под окном на весь экран обои стоят, поэтому мастер закрываем
 sleep 2; $W kobos-appearance --live aurora; sleep 30; echo; echo "WALL: $(moves)"; echo "CLEAR: $(grep -c kobos-clear /proc/$(pgrep -x xfdesktop | head -1)/maps) style $($W xfconf-query -c xfce4-desktop -lv | grep -c 'color-style *3')"; echo KTEST-WALL
 sleep 25; $W kobos-appearance --live /tmp/t.gif; sleep 20; echo; echo "GIF: $(moves)"; echo KTEST-GIF; sleep 15; $W kobos-appearance --wall /usr/share/kobos/walls/wave.jpg; sleep 8; if [ -e $F ]; then echo "OFF: no"; else echo "OFF: yes"; fi; echo KTEST-OFF
 $W kobos-appearance --live space; ($W kobos-settings wall >/dev/null 2>&1 &); sleep 20
 for I in $($W xprop -root _NET_CLIENT_LIST | sed 's/.*#//;s/,/ /g'); do $W xprop -id $I WM_CLASS | grep -q kobos-settings && break; done
 echo; echo "SETWIN: $($W sh -c "import -window $I /tmp/w.png; convert /tmp/w.png -format %k info:")"; $W sh -c 'import -window root /tmp/r.png; convert /tmp/r.png -resize 1100x -quality 80 /tmp/r.jpg'; echo SCREEN-BEGIN; base64 -w 100 /tmp/r.jpg; echo SCREEN-END; echo KTEST-SET) &   # окно нарисовано целиком, а не полоской
'''
DISK = '#!/bin/sh\nexec >/dev/ttyS0 2>&1\necho; echo KTEST-DISK\n' + INFO + THEME + 'echo KTEST-END; sync\n' + WALL

# обновление: человек поменял настройки, удалил программу и положил файлы; после обновления всё должно остаться
UP = lambda size: rf'''#!/bin/sh
exec >/dev/ttyS0 2>&1
echo; echo KTEST-UP; H=/home/{LOGIN}
mkdir -p "$H/Documents/Мои игры"; head -c 5000000 /dev/urandom > "$H/Documents/Мои игры/save.dat"; echo hi > $H/note.txt; chown -R {LOGIN}: $H/Documents $H/note.txt
sudo -u {LOGIN} env HOME=$H kobos-config set dock.size 66; sudo -u {LOGIN} touch $H/.config/kobos/welcome-done
kobos-admin autologin on {LOGIN}; kobos-admin grub 9 >/dev/null 2>&1
if command -v apt-get >/dev/null; then apt-get -y -q purge mousepad >/dev/null; else pacman -R --noconfirm mousepad >/dev/null; fi
snap() {{ find $H/Documents $H/note.txt $H/.config/kobos $H/.config/gtk-3.0 $H/.config/Thunar /etc/passwd /etc/shadow /etc/group /etc/fstab /etc/hostname /etc/sudoers /etc/sudoers.d /etc/lightdm/lightdm.conf.d/70-kobos-autologin.conf /etc/NetworkManager/system-connections -type f 2>/dev/null | sort | while read -r f; do sha256sum "$f"; done; }}
pk() {{ if command -v dpkg >/dev/null; then dpkg-query -W -f '${{db:Status-Abbrev}} ${{Package}}\n' | grep ^ii; else pacman -Qq; fi | sort; }}
snap > /tmp/s1; pk > /tmp/p1; head -c {size} /dev/vdc > /tmp/kobos-install.sh
bash /tmp/kobos-install.sh > /tmp/up.log 2>&1; echo "UPDATE: $?"; grep '  ! ' /tmp/up.log; tail -3 /tmp/up.log
snap > /tmp/s2; pk > /tmp/p2; if diff /tmp/s1 /tmp/s2; then echo "FILES: same"; else echo "FILES: changed"; fi
echo "GONE: $(comm -23 /tmp/p1 /tmp/p2 | wc -l) NEW: $(comm -13 /tmp/p1 /tmp/p2 | tr '\n' ' ')"; if command -v mousepad >/dev/null; then echo "REMOVED APP: back"; else echo "REMOVED APP: still removed"; fi
grep -h '^GRUB_TIMEOUT=' /etc/default/grub.d/kobos.cfg /etc/default/grub 2>/dev/null | tail -1; echo "VERSION: $(cat /usr/lib/kobos/version)"
python3 -c 'import sys; sys.path.insert(0,"/usr/lib/kobos"); import kobosupdate as k, time
for i in range(3):
    try: print("CHECK:", k.current(), k.check(), k.live())
    except Exception as e: print("CHECK: error", repr(e))
    time.sleep(5)'
echo KTEST-END; sync; exit
'''

class VM:
    def __init__(s, name, iso=None, disk=None, script=None, uefi=True, extra=None):
        s.name, s.ser = name, f'{OUT}/{name}-serial.log'; sk = f'/tmp/{name}.sock'
        if os.path.exists(sk): os.remove(sk)
        a = ['qemu-system-x86_64', '-accel', 'kvm', '-cpu', 'host', '-smp', '3', '-m', '4096', '-vga', 'none', '-device', 'VGA,xres=1920,yres=1080,vgamem_mb=32',
             '-device', 'virtio-tablet-pci', '-nic', 'user,model=virtio', '-display', 'none', '-serial', f'file:{s.ser}', '-qmp', f'unix:{sk},server,nowait']
        if uefi:
            v = '/tmp/vars.fd'
            if not os.path.exists(v): subprocess.run(['cp', VARS, v], check=True)
            a += ['-machine', 'q35', '-drive', f'if=pflash,format=raw,readonly=on,file={CODE}', '-drive', f'if=pflash,format=raw,file={v}']
        if iso: a += ['-drive', f'file={iso},format=raw,if=none,id=cd,readonly=on', '-device', 'usb-ehci', '-device', 'usb-storage,drive=cd,bootindex=0']
        if disk: a += ['-drive', f'file={disk},format=qcow2,if=virtio,cache=unsafe']
        if script:
            p = f'/tmp/{name}.img'; b = script.encode(); open(p, 'wb').write(b + b'\n' * (1048576 - len(b))); a += ['-drive', f'file={p},format=raw,if=virtio']
        if extra: a += ['-drive', f'file={extra},format=raw,if=virtio,readonly=on']
        s.p = subprocess.Popen(a, stderr=open(f'{OUT}/{name}-qemu.log', 'w')); s.k = socket.socket(socket.AF_UNIX)
        for _ in range(50):
            try: s.k.connect(sk); break
            except OSError: time.sleep(.2)
        s.f = s.k.makefile('rw'); s.f.readline(); s.q('qmp_capabilities')
    def q(s, c, **a):
        s.f.write(json.dumps({'execute': c, **({'arguments': a} if a else {})}) + '\n'); s.f.flush()
        while True:
            r = json.loads(s.f.readline())
            if 'return' in r or 'error' in r: return r
    def key(s, *k): s.q('send-key', keys=[{'type': 'qcode', 'data': x} for x in k]); time.sleep(.12)
    def text(s, t):
        for c in t: s.key(*KEYS.get(c, c).split('-') if c in KEYS else [c])
    def shot(s, n):
        p = f'/tmp/{n}.ppm'; s.q('screendump', filename=p); time.sleep(.5); subprocess.run(['convert', p, '-resize', '1280x', '-quality', '82', f'{OUT}/{n}.jpg']); print('снимок', n, flush=True)
    def log(s): return open(s.ser, errors='replace').read() if os.path.exists(s.ser) else ''
    def wait(s, what, sec):
        t = time.time()
        while time.time() - t < sec:
            if what in s.log(): return True
            if s.p.poll() is not None: return False
            time.sleep(2)
        return False
    def console(s, user, pw, dev):
        s.key('ctrl', 'alt', 'f3'); time.sleep(4); s.text(user + '\n'); time.sleep(3); s.text(pw + '\n'); time.sleep(4)
        s.text(f'sudo sh {dev}\n'); time.sleep(3)
        if user != 'kobos': s.text(pw + '\n')
        time.sleep(2); s.shot(s.name + '-console')
    def off(s):
        try: s.q('quit')
        except (OSError, ValueError): pass      # уже выключился сам
        s.p.wait(20)

def walls(v, n):
    """живые обои на экране рабочего стола"""
    v.wait('XVT:', 20); time.sleep(6); v.shot(f'{n}-theme')
    a = v.wait('KTEST-WALL', 150); v.shot(f'{n + 1}-live-1'); time.sleep(4); v.shot(f'{n + 2}-live-2'); b = v.wait('KTEST-GIF', 120); v.shot(f'{n + 3}-gif'); c = v.wait('KTEST-OFF', 90); v.shot(f'{n + 4}-usual'); v.wait('KTEST-SET', 150); v.shot(f'{n + 5}-settings')
    L = v.log(); g = re.search('SCREEN-BEGIN(.*?)SCREEN-END', L, re.S)      # снимок самого рабочего стола, а не консоли
    if g:
        import base64; open(f'{OUT}/{n + 6}-screen.jpg', 'wb').write(base64.b64decode(re.sub(r'[^A-Za-z0-9+/=]', '', g[1]))); L = L.replace(g[0], '')
    print(L[L.find('KTEST-END'):]); need(a and 'WALL: yes' in L, 'живые обои двигаются'); need(re.search('CLEAR: [1-9]', L), 'под значками видно анимацию'); need(b and 'GIF: yes' in L, 'свой GIF двигается'); m = re.search(r'SETWIN: (\d+)', L); need(m and int(m[1]) > 1000, 'окно настроек нарисовано целиком'); need(c and 'OFF: yes' in L, 'обычные обои вернулись')

if NEW:                                                             # самозапускаемый файл обновления лежит на отдельном диске
    size = os.path.getsize(NEW); X = '/tmp/new.img'; b = open(NEW, 'rb').read(); open(X, 'wb').write(b + b'\n' * (-len(b) % 1048576))
ok = True
def need(c, msg):
    global ok; print(('ОК   ' if c else 'ПЛОХО ') + msg, flush=True); ok &= bool(c)

if not NEW: v = VM('bios', iso=ISO, uefi=False); time.sleep(6); v.shot('1-bios-menu'); time.sleep(100); v.shot('2-bios-live'); v.off()
subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '/tmp/disk.qcow2', '40G'], check=True)
v = VM('live', iso=ISO, disk='/tmp/disk.qcow2', script=LIVE); time.sleep(120); v.shot('3-uefi-live'); v.console('kobos', 'live', '/dev/vdb')
need(v.wait('KTEST-END', 1800), 'установка дошла до конца'); L = v.log(); print(L[L.find('KTEST-LIVE'):]); v.shot('4-after-setup')
need(re.search(r'^P 100', L, re.M), 'установщик сообщил 100%'); need('INTERNET: ok' in L, 'интернет в живой системе'); v.off()
if NEW:
    v = VM('up', disk='/tmp/disk.qcow2', script=UP(size), extra=X); time.sleep(75); v.text(PASS + '\n'); time.sleep(50); v.shot('5-old-desktop'); v.console(LOGIN, PASS, '/dev/vdb')
    need(v.wait('KTEST-END', 1500), 'обновление дошло до конца'); L = v.log(); print(L[L.find('KTEST-UP'):])
    for t, m in (('UPDATE: 0', 'обновилось без ошибок'), ('FILES: same', 'файлы, пароли и настройки те же'), ('GONE: 0 ', 'ни одна программа не пропала'), ('still removed', 'удалённая программа не вернулась'), ('GRUB_TIMEOUT=9', 'время меню загрузки осталось'), ('VERSION: 1.2', 'стоит новая версия')): need(t in L, m)
    v.shot('6-after-update'); v.q('system_powerdown'); time.sleep(25); v.off()
    v = VM('disk', disk='/tmp/disk.qcow2', script=DISK); time.sleep(120); v.shot('7-new-desktop'); v.console(LOGIN, PASS, '/dev/vdb')      # пароль не вводим: вход без пароля должен остаться
    need(v.wait('KTEST-END', 180), 'обновлённая система отвечает'); L = v.log(); print(L[L.find('KTEST-DISK'):])
    need('RUN kobos-dock: yes' in L, 'вход без пароля остался, рабочий стол запущен'); need('THEME: yes' in L, 'тема включилась'); walls(v, 8); v.off(); sys.exit(0 if ok else 1)
v = VM('disk', disk='/tmp/disk.qcow2', script=DISK); time.sleep(75); v.shot('5-login'); v.text(PASS + '\n'); time.sleep(50); v.shot('6-desktop'); v.console(LOGIN, PASS, '/dev/vdb')
need(v.wait('KTEST-END', 180), 'система с диска отвечает'); L = v.log(); print(L[L.find('KTEST-DISK'):]); need('ext4' in L, 'система запущена с диска'); need('INTERNET: ok' in L, 'интернет после установки')
need('RUN kobos-dock: yes' in L, 'рабочий стол запущен после входа'); need('THEME: yes' in L, 'тема «Новый год» добавилась и включилась'); walls(v, 7); v.off()
sys.exit(0 if ok else 1)
