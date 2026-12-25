#!/usr/bin/env python3
"""Проверка образа KOBos в QEMU: живая система, установка на пустой диск, запуск с диска.
   python3 tests/vm.py <iso> <папка для снимков>"""
import json, os, re, socket, subprocess, sys, time
ISO, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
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
curl -fsSL -m 60 -o /tmp/theme.zip https://github.com/Kobkablood/KOB-os-beta-1/raw/main/themes/new-year.zip; chmod 644 /tmp/theme.zip
(setsid sudo -u {LOGIN} env $E kobos-theme --add /tmp/theme.zip >/dev/null 2>&1 &) ; sleep 12
if pgrep -f /usr/local/bin/kobos-theme >/dev/null; then echo "THEME: yes"; else echo "THEME: no"; fi
'''
DISK = '#!/bin/sh\nexec >/dev/ttyS0 2>&1\necho; echo KTEST-DISK\n' + INFO + THEME + 'echo KTEST-END; sync\nexit\n'

class VM:
    def __init__(s, name, iso=None, disk=None, script=None, uefi=True):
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
        s.q('quit'); s.p.wait(20)

ok = True
def need(c, msg):
    global ok; print(('ОК   ' if c else 'ПЛОХО ') + msg, flush=True); ok &= bool(c)

v = VM('bios', iso=ISO, uefi=False); time.sleep(6); v.shot('1-bios-menu'); time.sleep(100); v.shot('2-bios-live'); v.off()
subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '/tmp/disk.qcow2', '40G'], check=True)
v = VM('live', iso=ISO, disk='/tmp/disk.qcow2', script=LIVE); time.sleep(120); v.shot('3-uefi-live'); v.console('kobos', 'live', '/dev/vdb')
need(v.wait('KTEST-END', 1800), 'установка дошла до конца'); L = v.log(); print(L[L.find('KTEST-LIVE'):]); v.shot('4-after-setup')
need(re.search(r'^P 100', L, re.M), 'установщик сообщил 100%'); need('INTERNET: ok' in L, 'интернет в живой системе'); v.off()
v = VM('disk', disk='/tmp/disk.qcow2', script=DISK); time.sleep(75); v.shot('5-login'); v.text(PASS + '\n'); time.sleep(50); v.shot('6-desktop'); v.console(LOGIN, PASS, '/dev/vdb')
need(v.wait('KTEST-END', 180), 'система с диска отвечает'); L = v.log(); print(L[L.find('KTEST-DISK'):]); need('ext4' in L, 'система запущена с диска'); need('INTERNET: ok' in L, 'интернет после установки')
need('RUN kobos-dock: yes' in L, 'рабочий стол запущен после входа'); need('THEME: yes' in L, 'тема «Новый год» добавилась и включилась'); v.key('ctrl', 'alt', 'f7'); time.sleep(5); v.shot('7-desktop-again'); v.off()
sys.exit(0 if ok else 1)
