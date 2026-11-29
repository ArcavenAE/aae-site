#!/usr/bin/env bash
# Moves the tape media of one marvel release into the R2 bucket. Run by
# .github/workflows/media.yml.
#
#   media.sh fetch <tag> <dir>    download the release's .mp4 and .gif assets
#   media.sh upload <tag> <dir>   put them under media/marvel/<tag>/
#
# upload reads CLOUDFLARE_ACCOUNT_ID, R2_BUCKET and the AWS key variables. It
# never overwrites: a key that exists passes only when its stored sha256 is the
# sha256 of the file, so a run can be repeated after a partial one.
set -euo pipefail
export LC_ALL=C

die() {
  echo "$1" >&2
  exit "${2:-1}"
}

if [[ $# -ne 3 ]] || [[ $1 != fetch && $1 != upload ]]; then
  die "usage: media.sh fetch|upload <tag> <dir>" 2
fi
command=$1 tag=$2 dir=$3

# Also the rule for file names: both become part of the object key.
safe='^[A-Za-z0-9][A-Za-z0-9._-]*$'
[[ $tag =~ $safe ]] || die "bad tag: use letters, digits, '.', '_' and '-'"

if [[ $command == fetch ]]; then
  mkdir -p "$dir"
  exec gh release download "$tag" --repo ArcavenAE/marvel --dir "$dir" \
    --pattern '*.mp4' --pattern '*.gif'
fi

for name in CLOUDFLARE_ACCOUNT_ID R2_BUCKET; do
  [[ -n ${!name:-} ]] || die "$name is not set"
done

# Check the whole set before the first upload.
files=()
for ext in mp4 gif; do
  found=("$dir"/*."$ext")
  [[ -e ${found[0]} ]] || die "no .$ext file in $dir"
  files+=("${found[@]}")
done
for file in "${files[@]}"; do
  [[ ${file##*/} =~ $safe ]] || die "bad file name: ${file##*/}"
done

# Path style keeps the bucket out of the host name, so the workflow allows only
# the account's host. R2 does not need the CLI's default checksums.
config=$(mktemp "${TMPDIR:-/tmp}/aws-config.XXXXXX")
trap 'rm -f "$config"' EXIT
printf '[default]\ns3 =\n    addressing_style = path\n' >"$config"
export AWS_CONFIG_FILE=$config
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required

endpoint="https://${CLOUDFLARE_ACCOUNT_ID}.r2.cloudflarestorage.com"

for file in "${files[@]}"; do
  name=${file##*/}
  case $name in
    *.mp4) type=video/mp4 ;;
    *) type=image/gif ;;
  esac
  sum=$(sha256sum "$file")
  sum=${sum%% *}
  key="media/marvel/${tag}/${name}"

  if error=$(aws s3api put-object \
    --endpoint-url "$endpoint" --bucket "$R2_BUCKET" --key "$key" \
    --body "$file" --content-type "$type" \
    --cache-control 'public, max-age=31536000, immutable' \
    --metadata "sha256=${sum}" \
    --if-none-match '*' 2>&1 >/dev/null); then
    echo "uploaded: $key"
    continue
  fi

  if ! stored=$(aws s3api head-object \
    --endpoint-url "$endpoint" --bucket "$R2_BUCKET" --key "$key" \
    --query Metadata.sha256 --output text); then
    echo "$error" >&2
    die "upload failed: $key"
  fi
  if [[ $stored != "$sum" ]]; then
    echo "$error" >&2
    die "$key exists and differs: stored sha256 ${stored}, this file ${sum}"
  fi
  echo "already uploaded: $key"
done
