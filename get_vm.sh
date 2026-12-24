set -e
curl -fsSL --retry 5 -C - -o data/Ubuntu.qcow2.zip 'https://modelscope.cn/datasets/xlangai/ubuntu_osworld/resolve/master/Ubuntu.qcow2.zip'
echo 'b795b6cd4c69b252c1b4f10150a347795555032501b60fd031751ed09b896712  data/Ubuntu.qcow2.zip' | sha256sum -c -
