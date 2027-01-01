#!/usr/bin/env bash
# Download the public test conversations into backend/data (never committed).
#   ./evaluation/get_data.sh            transcripts and notes, small
#   ./evaluation/get_data.sh --audio    also the PriMock57 recordings, about 2 GB, needs Git LFS
#   ./evaluation/get_data.sh --speech   also real medical speech and labelled abstracts, about 260 MB
#   ./evaluation/get_data.sh --terms    also the two lists behind conditions.txt, 8 MB
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
export GIT_LFS_SKIP_SMUDGE=1
[ -d data/aci-bench ] || git clone --depth 1 https://github.com/wyim/aci-bench data/aci-bench
[ -d data/primock57 ] || git clone --depth 1 https://github.com/babylonhealth/primock57 data/primock57
if [ "${1:-}" = "--audio" ]; then
  git lfs version >/dev/null 2>&1 || { echo "Install Git LFS first: https://git-lfs.com"; exit 1; }
  git -C data/primock57 lfs pull --include "audio/*"
fi
if [ "${1:-}" = "--speech" ]; then
  hub=https://huggingface.co/datasets
  mkdir -p data/eka data/bc5cdr
  for i in 0 1 2 3 4 5 6 7; do
    [ -f data/eka/en-$i.parquet ] && continue
    curl -fL --retry 3 -o data/eka/part "$hub/ekacare/eka-medical-asr-evaluation-dataset/resolve/main/en/test-0000$i.parquet"
    mv data/eka/part data/eka/en-$i.parquet
  done
  if [ ! -d data/bc5cdr/CDR_Data ]; then
    curl -fL --retry 3 -o data/bc5cdr/CDR_Data.zip "$hub/bigbio/bc5cdr/resolve/main/CDR_Data.zip"
    unzip -q data/bc5cdr/CDR_Data.zip "CDR_Data/CDR.Corpus.v010516/*" -d data/bc5cdr
  fi
fi
if [ "${1:-}" = "--terms" ]; then
  mkdir -p data/ontology
  for file in SymptomOntology/main/src/ontology/symp.obo HumanDiseaseOntology/main/src/ontology/doid.obo; do
    curl -fL --retry 3 -o "data/ontology/$(basename "$file")" "https://raw.githubusercontent.com/DiseaseOntology/$file"
  done
fi
echo "Ready in backend/data"
