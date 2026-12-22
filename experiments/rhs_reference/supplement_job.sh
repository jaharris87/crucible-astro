#!/bin/bash -l
#SBATCH --qos=shared
#SBATCH --constraint=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=2G
#SBATCH --time=12:00:00
#SBATCH --job-name=crucible-d019-supplement
#SBATCH --output=slurm-%j.out
# Arguments are the isolated, reviewed scratch bundle and its manifest SHA-256.
set -euo pipefail
umask 077
test "$#" -eq 2
cd "$1"
approved_bundle_sha=$2
test -n "${SLURM_JOB_ID:?Batch allocation required}"
printf '%s  supplement-manifest.json\n' "$approved_bundle_sha" | sha256sum -c -
(set -o noclobber; printf '%s\n' "$SLURM_JOB_ID" > job-id.txt)
trap 'status=$?; printf "%s\n" "$status" > job-exit.txt; date -u > job-end.txt' EXIT
date -u > job-start.txt
scontrol show job "$SLURM_JOB_ID" > job-allocation.txt
lscpu > job-hardware.txt
grep -Eq '^Architecture:[[:space:]]+x86_64$' job-hardware.txt
grep -Eq '^Model name:[[:space:]]+AMD EPYC 7763 64-Core Processor$' job-hardware.txt
uname -a > job-uname.txt
module load cpu
module load intel/2025.3
module load PrgEnv-intel/8.7.0
module load cray-hdf5-parallel/1.14.3.9
export LD_LIBRARY_PATH="$CRAY_LD_LIBRARY_PATH:${LD_LIBRARY_PATH-}"
export OMP_NUM_THREADS=1
mkdir python-shim
ln -s /opt/cray/pe/python/3.12.12/bin/python3 python-shim/python3
export PATH="$PWD/python-shim:$PATH"
module list > job-modules.txt 2>&1
printf 'PATH=%s\nLD_LIBRARY_PATH=%s\nPYTHONPATH=%s\nPYTHONHOME=%s\nOMP_NUM_THREADS=%s\n' \
  "$PATH" "$LD_LIBRARY_PATH" "${PYTHONPATH-}" "${PYTHONHOME-}" "$OMP_NUM_THREADS" > job-selected-env.txt
check_tool() {
  printf '%s  %s\n' "$2" "$(command -v "$1")" | sha256sum -c -
}
check_tool python3 16949501ae4b1185beacd6fb9df5867c27d1bf72ee6c1bfd46b0189f2a96b02d
check_tool h5pfc 53f0766e233f32add26d151043f05665cb20016489e7695122d289062e5761d6
check_tool ftn 59dcb81e235e1c34522071ca42afe945007ca1b5507e728680d85c2ee7b21d01
check_tool ifx e4df8fb0bcbbb8f71cc37b5f2d0ccfdc8d7a9ca3c98457137c8e71152122e540
python3 supplement.py verify .
python3 supplement.py verify-runtime .
/usr/bin/time -v -o build-time.txt bash build.sh
/usr/bin/time -v -o run-time.txt python3 supplement.py run . "$approved_bundle_sha"
