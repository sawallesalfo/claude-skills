#!/usr/bin/env bash
# status.sh: read-only status of a local QA stack. It changes nothing.
#
# It shows:
#   1. whether Docker answers,
#   2. each container of a compose project (state, health, restart count,
#      image age), and whether a container runs an older image than the one
#      its tag points to now (image rebuilt, container not recreated),
#   3. whether given ports are free or taken, and by which process,
#   4. whether given HTTP URLs answer.
#
# Exit code: 0 when nothing looks wrong, 1 when at least one problem was found,
# 2 on a usage error.
#
# Usage: status.sh [-f COMPOSE_FILE] [-n PROJECT] [-p PORT[,PORT...]] [-u URL]...
#   -f  compose file (default: docker-compose.yml, docker-compose.yaml,
#       compose.yml or compose.yaml in the current directory, if any)
#   -n  compose project name, when the stack was started with `-p NAME` (the
#       default is the name of the compose file's directory)
#   -p  extra ports to check, for example the ones of processes started
#       outside Docker (a dev server, a jar); repeatable
#   -u  health URL to probe, repeatable; TLS verification is never disabled
set -u

usage() {
  sed -n '2,/^set -u/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'
}

file=""
project=""
ports=""
urls=""
while getopts "f:n:p:u:h" opt; do
  case "$opt" in
    f) file="$OPTARG" ;;
    n) project="$OPTARG" ;;
    p) ports="$ports,$OPTARG" ;;
    u) urls="$urls $OPTARG" ;;
    *) usage; exit 2 ;;
  esac
done

problems=0
bad() { problems=$((problems + 1)); printf '  PROBLEM: %s\n' "$*"; }

if [ -z "$file" ]; then
  for f in docker-compose.yml docker-compose.yaml compose.yml compose.yaml; do
    if [ -f "$f" ]; then file="$f"; break; fi
  done
fi

echo "== Docker"
docker_ok=0
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  echo "  running"
  docker_ok=1
else
  bad "Docker does not answer (start Docker Desktop or the daemon)"
fi

compose_ports=""
if [ -n "$file" ] && [ "$docker_ok" = 1 ]; then
  echo "== Containers ($file)"
  if [ ! -f "$file" ]; then
    bad "compose file not found: $file"
  else
    pflag=""
    [ -n "$project" ] && pflag="-p $project"
    # shellcheck disable=SC2086
    rows=$(docker compose $pflag -f "$file" ps -a \
      --format '{{.Name}}|{{.Service}}|{{.State}}|{{.Health}}|{{.Image}}|{{.Ports}}' 2>&1)
    rc=$?
    if [ $rc -ne 0 ]; then
      bad "docker compose ps failed: $rows"
    elif [ -z "$rows" ]; then
      bad "no container for this project: the stack is down"
    else
      while IFS='|' read -r name service state health image cports; do
        [ -z "$name" ] && continue
        # Compose prints the image id instead of its name once a tag has moved
        # to another image, so read the reference the container was created from.
        ref=$(docker inspect -f '{{.Config.Image}}' "$name" 2>/dev/null)
        [ -z "$ref" ] && ref="$image"
        running_img=$(docker inspect -f '{{.Image}}' "$name" 2>/dev/null)
        created=$(docker image inspect -f '{{.Created}}' "$running_img" 2>/dev/null | cut -c1-16)
        restarts=$(docker inspect -f '{{.RestartCount}}' "$name" 2>/dev/null)
        printf '  %-28s %-9s health=%-9s restarts=%-4s image=%s (built %s)\n' \
          "$service" "$state" "${health:--}" "${restarts:-?}" "$ref" "${created:-unknown}"
        [ "$state" != "running" ] && bad "$service is $state"
        if [ "${restarts:-0}" -ge 3 ] 2>/dev/null; then
          bad "$service restarted $restarts times (crash loop? check its logs and its dependencies)"
        fi
        if [ -n "$health" ] && [ "$health" != "healthy" ]; then
          bad "$service health is $health"
        fi
        tag_img=$(docker image inspect -f '{{.Id}}' "$ref" 2>/dev/null)
        if [ -n "$running_img" ] && [ -n "$tag_img" ] && [ "$running_img" != "$tag_img" ]; then
          bad "$service runs an older image than '$ref' now points to (rebuilt but not recreated?)"
        fi
        found=$(printf '%s' "$cports" | grep -oE '[0-9]+->' | tr -d '>-')
        [ -n "$found" ] && compose_ports="$compose_ports,$(printf '%s' "$found" | tr '\n' ',')"
      done <<EOF
$rows
EOF
    fi
  fi
elif [ -n "$file" ]; then
  echo "== Containers ($file)"
  echo "  skipped, Docker does not answer"
fi

all_ports=$(printf '%s,%s' "$compose_ports" "$ports" | tr ',' '\n' | grep -E '^[0-9]+$' | sort -n | uniq)
if [ -n "$all_ports" ]; then
  echo "== Ports"
  for p in $all_ports; do
    line=$(lsof -nP -iTCP:"$p" -sTCP:LISTEN 2>/dev/null | awk 'NR==2 {print $1 " (pid " $2 ")"}')
    if [ -z "$line" ]; then
      printf '  %-6s free\n' "$p"
    else
      case "$line" in
        *[Dd]ocke*|*[Oo]rb*|*[Cc]olima*|*[Ll]ima*|*vpnkit*) owner="Docker" ;;
        *) owner="outside Docker" ;;
      esac
      printf '  %-6s in use by %s, %s\n' "$p" "$line" "$owner"
    fi
  done
fi

if [ -n "$urls" ]; then
  echo "== HTTP"
  for u in $urls; do
    code=$(curl -s -o /dev/null --max-time 5 -w '%{http_code}' "$u")
    rc=$?
    if [ $rc -ne 0 ]; then
      case $rc in
        7)  why="connection refused (nothing listens there)" ;;
        28) why="timed out after 5 s" ;;
        35|51|58|60) why="TLS problem (curl exit $rc): fix the CA bundle, do not disable verification" ;;
        *)  why="curl exit $rc" ;;
      esac
      bad "$u : $why"
    else
      case "$code" in
        2*|3*) printf '  %s %s\n' "$code" "$u" ;;
        *) bad "$u answered $code" ;;
      esac
    fi
  done
fi

echo "== Summary"
if [ "$problems" -eq 0 ]; then
  echo "  OK, nothing looks wrong"
  exit 0
fi
echo "  $problems problem(s) found"
exit 1
