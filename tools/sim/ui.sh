# ui 요소 목록: clickable bounds text
ADB=/e/tools/android-sdk/platform-tools/adb.exe
$ADB exec-out uiautomator dump /dev/tty 2>/dev/null | python -c "
import sys,re
x=sys.stdin.read()
for m in re.finditer(r'<node [^>]*>',x):
    n=m.group(0); g=lambda k:(re.search(k+r'=\"([^\"]*)\"',n) or [None,''])[1]
    if g('text') or g('resource-id').endswith('edit') or 'EditText' in g('class'): print(g('class').split('.')[-1],g('bounds'),g('text')[:60])
"
