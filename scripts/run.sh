#!/usr/bin/env bash
set -euo pipefail

IMG="${KENSAN_IMG:-distro.img}"
MEM="${KENSAN_VM_MEM:-6G}"
SMP="${KENSAN_VM_SMP:-4}"
USE_GL=1
SNAPSHOT_ARGS=(-snapshot)
EXTRA_ARGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --no-gl)
      USE_GL=0
      shift
      ;;
    --rw|--persistent|--no-snapshot)
      SNAPSHOT_ARGS=()
      shift
      ;;
    --mem)
      MEM="$2"
      shift 2
      ;;
    *)
      EXTRA_ARGS+=("$1")
      shift
      ;;
  esac
done

OVMF_CODE=""
OVMF_VARS_TEMPLATE=""
for pair in \
  "/usr/share/edk2-ovmf/OVMF_CODE.fd:/usr/share/edk2-ovmf/OVMF_VARS.fd" \
  "/usr/share/edk2/OvmfX64/OVMF_CODE.fd:/usr/share/edk2/OvmfX64/OVMF_VARS.fd" \
  "/usr/share/OVMF/OVMF_CODE.fd:/usr/share/OVMF/OVMF_VARS.fd"
do
  code="${pair%%:*}"
  vars="${pair##*:}"
  if [ -f "$code" ] && [ -f "$vars" ]; then
    OVMF_CODE="$code"
    OVMF_VARS_TEMPLATE="$vars"
    break
  fi
done

if [ -z "$OVMF_CODE" ]; then
  echo "OVMF UEFI firmware не найден (установите sys-firmware/edk2-bin или sys-firmware/edk2-ovmf)." >&2
  exit 1
fi

OVMF_VARS_LOCAL="ovmf_vars.fd"
if [ ! -f "$OVMF_VARS_LOCAL" ]; then
  cp "$OVMF_VARS_TEMPLATE" "$OVMF_VARS_LOCAL"
  chmod 0644 "$OVMF_VARS_LOCAL"
fi

if [ "$USE_GL" -eq 1 ] && qemu-system-x86_64 -device help 2>&1 | grep -q '"virtio-vga-gl"'; then
  GPU_ARGS=(-device virtio-vga-gl,hostmem=2G -display gtk,gl=on)
else
  if [ "$USE_GL" -eq 1 ]; then
    echo "Примечание: QEMU собран без virtio-vga-gl (USE=virgl); используется KMS fallback virtio-vga." >&2
  fi
  GPU_ARGS=(-device virtio-vga -display gtk)
fi

exec qemu-system-x86_64 \
  -enable-kvm \
  -cpu host \
  -smp "$SMP" \
  -m "$MEM" \
  -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
  -drive if=pflash,format=raw,file="$OVMF_VARS_LOCAL" \
  -drive file="$IMG",format=raw,if=none,id=nvm \
  -device nvme,serial=kensan,drive=nvm \
  "${GPU_ARGS[@]}" \
  -audiodev pipewire,id=snd0 \
  -device intel-hda \
  -device hda-duplex,audiodev=snd0 \
  -nic user,model=virtio-net-pci \
  -device qemu-xhci \
  -device usb-tablet \
  -serial stdio \
  "${SNAPSHOT_ARGS[@]}" \
  "${EXTRA_ARGS[@]}"
