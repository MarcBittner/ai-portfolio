#!/bin/bash
# Jamf policy script: restart the Sophos agent. Never run when tamper protection is off.
set -eu
launchctl kickstart -k system/com.sophos.endpoint.scanextension 2>/dev/null \
  || /Library/Sophos\ Anti-Virus/SophosServiceManager.app/Contents/MacOS/SophosServiceManager --restart
