import sys,re,time,os
src=open('tests/vm.py',encoding='utf-8').read(); sys.argv=['vm',sys.argv[1],sys.argv[2]]; exec(src[:src.index('if NEW:   ')] if 'if NEW:   ' in src else src[:src.index('ok = True')])
S=r'''#!/bin/sh
exec >/dev/ttyS0 2>&1
P=$(pgrep -f /usr/local/bin/kobos-dock | head -1); U=$(stat -c %U /proc/$P); E=$(tr '\0' '\n' < /proc/$P/environ | grep -E '^(DISPLAY|DBUS_SESSION_BUS_ADDRESS|XAUTHORITY|XDG_RUNTIME_DIR|LANG)='); W="sudo -u $U env $E"
V=$(ps -C Xorg -o tty= | head -1 | tr -dc 0-9); chvt $V; sleep 3; pkill -f kobos-welcome; sleep 2
echo "VER $(dpkg-query -W picom libwebkit2gtk-4.1-0 xserver-xorg-core libgl1-mesa-dri 2>/dev/null | tr '\n' ' ') VT $V"; ps -ef | grep -E '[p]icom'; $W glxinfo -B | grep -i renderer; grep -iE 'glamor|modeset|shadow|driver' /var/log/Xorg.0.log | head -20
C=/run/user/$(id -u $U)/picom-soft.conf
t() { n=$1; shift; pkill -f kobos-settings; sleep 2; ($W "$@" >/tmp/$n.log 2>&1 &); sleep 14; w=$($W xwininfo -root -tree | grep -iE '"(kobos-settings|kobos-app|kobos-notes)' | grep -E '[5-9][0-9][0-9]x|1[0-9][0-9][0-9]x' | head -1); echo "$n: $w"; id=$(echo $w | awk '{print $1}'); [ -n "$id" ] && $W import -window $id /tmp/$n.png 2>/dev/null && echo "$n inner: $($W convert /tmp/$n.png -format '%k colors mean %[fx:mean]' info:)"; echo; echo "SHOT $n"; sleep 6; }
pic() { pkill -f kobos-compositor; pkill -x picom; sleep 1; [ -n "$1" ] && ($W picom --config $1 >/tmp/pic.log 2>&1 &); sleep 2; }
t a-usual kobos-settings wall
t b-nodmabuf env WEBKIT_DISABLE_DMABUF_RENDERER=1 kobos-settings wall
t c-nocomp env WEBKIT_DISABLE_COMPOSITING_MODE=1 kobos-settings wall
t d-notes gtk-launch kobos-notes
pkill -f kobos-app
sed 's/^use-damage.*/use-damage = false;/' $C > /tmp/p1.conf; sed 's/^fading.*/fading = false;/' $C > /tmp/p2.conf; sed 's/^xrender-sync-fence.*//' $C > /tmp/p3.conf; sed 's/^detect-client-opacity.*//;s/^detect-transient.*//' $C > /tmp/p4.conf; chmod 644 /tmp/p?.conf
pic /tmp/p1.conf; t e-nodamage kobos-settings wall
pic /tmp/p2.conf; t f-nofade kobos-settings wall
pic /tmp/p3.conf; t g-nofence kobos-settings wall
pic ""; t h-nopicom kobos-settings wall
pic $C; t i-again kobos-settings wall
cat /tmp/pic.log | tail -5; cat /tmp/a-usual.log | tail -5
echo DBG-END
'''
v=VM('dbg',iso=ISO,script=S); time.sleep(130); v.console('kobos','live','/dev/vda'); done=set(); t0=time.time()
while time.time()-t0<900:
    L=v.log()
    for m in re.findall(r'^SHOT (\S+)',L,re.M):
        if m not in done: done.add(m); v.shot(m)
    if 'DBG-END' in L: break
    time.sleep(1)
print(v.log()[v.log().find('VER '):]); v.off()
