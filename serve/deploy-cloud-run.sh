#!/bin/bash
# Put the scoring server on Google Cloud Run, or take it away again.
#   bash serve/deploy-cloud-run.sh ACCOUNT PROJECT
#   bash serve/deploy-cloud-run.sh ACCOUNT PROJECT --delete
# It makes three things, all named sure-and-wrong: an image repository, a service account with no roles, and a public service.
# It stops if something with that name exists that it did not make. Do not run it twice at the same time. It runs only while a request is open.
# Cost: normal use fits the free tier. If strangers kept it busy for 6 days: about 12 USD, or 18 USD if the free tier is already used.
# Cloud Run can start a second instance for a short time, so this is an estimate and not a hard limit. The stored image is 1.6 GB.
set -euo pipefail
usage() { echo "usage: $0 ACCOUNT PROJECT [--delete]" >&2; exit 2; }
[ $# -eq 2 ] || { [ $# -eq 3 ] && [ "$3" = --delete ]; } || usage
case "$1$2" in -*|*' '*) usage;; esac
ACCOUNT=$1; PROJECT=$2; MODE=${3:-deploy}; REGION=us-central1; NAME=sure-and-wrong; MARK="Sure and Wrong scorer"
SA=$NAME@$PROJECT.iam.gserviceaccount.com; HOSTNAME_AR=$REGION-docker.pkg.dev; IMAGE=$HOSTNAME_AR/$PROJECT/$NAME/server
HERE=$(cd "$(dirname "$0")" && pwd)
G() { gcloud --account "$ACCOUNT" --project "$PROJECT" --quiet "$@"; }

# Prints nothing if the thing does not exist, "ours" if this script made it. Anything else stops the script. A failed lookup stops it too.
owner() {
  local found
  case $1 in
    service) found=$(G run services list --region "$REGION" --filter="metadata.name=$NAME" --format='csv[no-heading](metadata.name,metadata.labels.made-by)');;
    repo) found=$(G artifacts repositories list --location "$REGION" --filter="name:repositories/$NAME" --format='csv[no-heading](name.basename(),labels.made-by)');;
    account) found=$(G iam service-accounts list --filter="email=$SA" --format='csv[no-heading](email,displayName)');;
  esac || { echo "could not look up the $1" >&2; return 1; }
  case $found in
    '') ;;
    "$NAME,$NAME-script"|"$SA,$MARK") echo ours;;
    *) echo "a $1 named $NAME exists and this script did not make it: $found" >&2; return 1;;
  esac
}

if [ "$MODE" = deploy ]; then
  [ "$(G billing projects describe "$PROJECT" --format='value(billingEnabled)')" = True ] || { echo "billing is off for $PROJECT" >&2; exit 1; }
  [ "$(docker image inspect "$NAME:amd64" -f '{{.Os}}/{{.Architecture}}')" = linux/amd64 ] ||
    { echo "first: docker build --platform linux/amd64 -f serve/Dockerfile -t $NAME:amd64 ." >&2; exit 1; }
  G services enable run.googleapis.com artifactregistry.googleapis.com iam.googleapis.com
fi
service=$(owner service); repo=$(owner repo); account=$(owner account)

if [ "$MODE" = --delete ]; then
  [ -z "$service" ] || G run services delete "$NAME" --region "$REGION"
  [ -z "$repo" ] || G artifacts repositories delete "$NAME" --location "$REGION"
  [ -z "$account" ] || G iam service-accounts delete "$SA"
  echo "nothing named $NAME is left in $PROJECT"; exit
fi

[ -n "$repo" ] || G artifacts repositories create "$NAME" --repository-format docker --location "$REGION" --labels "made-by=$NAME-script"
[ -n "$account" ] || G iam service-accounts create "$NAME" --display-name "$MARK"
# The login goes to a file in a temporary folder. "docker login" would put it in the macOS keychain, next to your own logins.
DOCKER_HOST=$(docker context inspect -f '{{.Endpoints.docker.Host}}'); export DOCKER_HOST
DOCKER_CONFIG=$(mktemp -d); export DOCKER_CONFIG; trap 'rm -rf "${DOCKER_CONFIG:?}"' EXIT
token=$(G auth print-access-token); [ -n "$token" ] || { echo "no access token" >&2; exit 1; }
auth=$(printf 'oauth2accesstoken:%s' "$token" | base64 | tr -d '\n')
(umask 077; printf '{"auths":{"%s":{"auth":"%s"}}}' "$HOSTNAME_AR" "$auth" > "$DOCKER_CONFIG/config.json")
TAG=$IMAGE:$(date -u +%Y%m%d%H%M%S)
docker tag "$NAME:amd64" "$TAG"
pushed=$(docker push "$TAG"); digest=$(printf '%s\n' "$pushed" | grep -oE 'sha256:[0-9a-f]{64} size' | tail -1 | cut -d' ' -f1)
[ -n "$digest" ] || { echo "no digest from docker push" >&2; exit 1; }
# Requests that come together wait inside the server, which scores one at a time. With --concurrency 1 Cloud Run would refuse them.
G run deploy "$NAME" --image "$IMAGE@$digest" --region "$REGION" --service-account "$SA" --labels "made-by=$NAME-script" --allow-unauthenticated \
  --port 8080 --cpu 1 --memory 4Gi --concurrency 8 --max 1 --max-instances 1 --min 0 --timeout 1800 --cpu-throttling --cpu-boost \
  --startup-probe tcpSocket.port=8080,periodSeconds=10,failureThreshold=24,timeoutSeconds=5
url=$(G run services describe "$NAME" --region "$REGION" --format='value(status.url)'); [ -n "$url" ] || { echo "no URL" >&2; exit 1; }
python3 "$HERE/check.py" "$url" && echo "ready: $url"
