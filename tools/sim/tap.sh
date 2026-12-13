# tap.sh "<글자>" : 그 글자로 끝나는 요소 가운데를 누른다
S="$(dirname "$0")"
B=$(bash $S/ui.sh | grep -E "$1\$" | head -1 | grep -o "\[[0-9,]*\]\[[0-9,]*\]")
XY=$(python -c "import re;a=list(map(int,re.findall(r'\d+','$B')));print((a[0]+a[2])//2,(a[1]+a[3])//2)")
/e/tools/android-sdk/platform-tools/adb.exe shell input tap $XY
