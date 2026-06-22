#!/bin/bash
# 下载并安装 Apache JMeter
set -e

VERSION="${1:-5.6.3}"
JMETER_HOME="${2:-/usr/local/jmeter}"

echo "[JMeter Installer] Downloading Apache JMeter ${VERSION}..."

# 尝试下载（阿里云镜像优先）
MIRROR_URL="https://mirrors.aliyun.com/apache/jmeter/binaries/apache-jmeter-${VERSION}.tgz"
ARCHIVE_URL="https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-${VERSION}.tgz"

if curl -fSL --retry 3 --retry-delay 5 "$MIRROR_URL" -o /tmp/jmeter.tgz 2>/dev/null; then
    echo "[JMeter Installer] Downloaded from Aliyun mirror"
elif curl -fSL --retry 3 --retry-delay 5 "$ARCHIVE_URL" -o /tmp/jmeter.tgz 2>/dev/null; then
    echo "[JMeter Installer] Downloaded from Apache archive"
else
    echo "[JMeter Installer] Failed to download JMeter"
    exit 1
fi

echo "[JMeter Installer] Extracting..."
tar -xzf /tmp/jmeter.tgz -C /tmp

echo "[JMeter Installer] Installing to ${JMETER_HOME}..."
rm -rf "${JMETER_HOME}"
mv "/tmp/apache-jmeter-${VERSION}" "${JMETER_HOME}"

rm -f /tmp/jmeter.tgz
echo "[JMeter Installer] Done! JMeter installed at ${JMETER_HOME}/bin/jmeter"
