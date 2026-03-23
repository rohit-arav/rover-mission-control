#!/usr/bin/env bash
set -euo pipefail

EXPECTED_OWNER="${1:-rohit-arav}"
BRANCH="${2:-$(git branch --show-current)}"
REMOTE_NAME="${3:-origin}"

if ! command -v gh >/dev/null 2>&1; then
  echo "ERROR: GitHub CLI (gh) is not installed."
  exit 1
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "ERROR: Run this inside a git repository."
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "ERROR: gh is not authenticated. Run: gh auth login -h github.com"
  exit 1
fi

AUTH_USER="$(gh api user --jq .login)"
REMOTE_URL="$(git remote get-url "${REMOTE_NAME}" 2>/dev/null || true)"

if [[ -z "${REMOTE_URL}" ]]; then
  echo "ERROR: Remote '${REMOTE_NAME}' is not configured."
  exit 1
fi

REMOTE_PATH="$(printf "%s" "${REMOTE_URL}" | sed -E 's#^(git@github.com:|https://github.com/)##' | sed -E 's#\.git$##')"
REMOTE_OWNER="$(printf "%s" "${REMOTE_PATH}" | cut -d'/' -f1)"
REMOTE_REPO="$(printf "%s" "${REMOTE_PATH}" | cut -d'/' -f2)"

echo "gh authenticated user: ${AUTH_USER}"
echo "remote ${REMOTE_NAME}: ${REMOTE_URL}"
echo "target owner/repo: ${REMOTE_OWNER}/${REMOTE_REPO}"
echo "target branch: ${BRANCH}"

if [[ "${REMOTE_OWNER}" != "${EXPECTED_OWNER}" ]]; then
  echo "ERROR: Remote owner '${REMOTE_OWNER}' does not match expected '${EXPECTED_OWNER}'."
  echo "To fix:"
  echo "  git remote set-url ${REMOTE_NAME} https://github.com/${EXPECTED_OWNER}/${REMOTE_REPO}.git"
  exit 1
fi

if [[ "${AUTH_USER}" != "${EXPECTED_OWNER}" ]]; then
  echo "ERROR: gh authenticated user '${AUTH_USER}' does not match expected '${EXPECTED_OWNER}'."
  echo "Re-authenticate with:"
  echo "  gh auth logout -h github.com -u ${AUTH_USER}"
  echo "  gh auth login -h github.com"
  exit 1
fi

echo "Checks passed. Pushing ${BRANCH} to ${REMOTE_NAME}..."
git push "${REMOTE_NAME}" "${BRANCH}"
echo "Push completed."
