#!/usr/bin/env bash
set -euo pipefail

tag=$GITHUB_REF_NAME
assets=(
  "$1"/colloquial-persian-{zh,en}.{pdf,epub}
  "$1"/colloquial-persian-{zh,en}-offline.zip
  "$1/SHA256SUMS"
)

# The tag lookup also finds an unpublished draft left by an interrupted upload.
state=$(gh api graphql \
  -f owner="${GH_REPO%/*}" -f repo="${GH_REPO#*/}" -f tag="$tag" \
  -f query='query($owner: String!, $repo: String!, $tag: String!) {
    repository(owner: $owner, name: $repo) { release(tagName: $tag) { isDraft } }
  }' --jq '.data.repository.release | if . == null then "new" elif .isDraft then "draft" else "published" end')

if [[ "$state" == published ]]; then
  names=$(gh release view --json assets --jq '.assets[].name' -- "$tag")
  for file in "${assets[@]}"; do
    if ! grep -Fxq -- "${file##*/}" <<< "$names"; then
      echo "Published release $tag is missing ${file##*/}." >&2
      exit 1
    fi
  done
  echo "Release $tag has already been published."
  exit 0
fi

if [[ "$state" == new ]]; then
  gh release create --draft --verify-tag --title "$tag" \
    --notes '中英文电子书 · English and Simplified Chinese editions. PDF, EPUB and offline HTML (ZIP).' -- "$tag"
fi

gh release upload --clobber -- "$tag" "${assets[@]}"

# A tag can be moved or deleted while the books are being built and uploaded.
git fetch --quiet --no-tags origin "refs/tags/$tag"
if [[ "$(git rev-parse 'FETCH_HEAD^{commit}')" != "$(git rev-parse HEAD)" ]]; then
  echo "Tag $tag has moved since this build started." >&2
  exit 1
fi
gh release edit --draft=false -- "$tag"
