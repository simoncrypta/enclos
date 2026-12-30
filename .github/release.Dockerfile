FROM debian:bookworm-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl binutils libc6-dev
WORKDIR /tmp
ENV HOME=/tmp

FROM base AS build
RUN apt-get install -y --no-install-recommends clang-16
COPY package.blood .
RUN version=$(awk -F'"' '/toolchain:/ {print $2}' package.blood) && \
    archive="blood-$version-linux-x86_64.tar.gz" && \
    curl -fsSLO "https://github.com/anomalyco/blood/releases/download/v$version/$archive" && \
    echo "e17a873659d8efbc8b772a50fdfda5d4caa34918f03d69b7bbc519028aceda94  $archive" | sha256sum -c - && \
    mkdir /opt/blood && tar -xzf "$archive" -C /opt/blood
ENV PATH=/opt/blood:/usr/lib/llvm-16/bin:$PATH BLOOD_TOOLCHAIN=local BLOOD_CPU=generic

FROM base AS test
# The CLI suite builds a small C interposer and calls filefrag on btrfs.
RUN apt-get install -y --no-install-recommends \
    gcc make xz-utils zlib1g-dev python3 e2fsprogs
RUN curl -fsSLO https://www.kernel.org/pub/software/scm/git/git-2.46.0.tar.xz && \
    echo '7f123462a28b7ca3ebe2607485f7168554c2b10dfc155c7ec46300666ac27f95  git-2.46.0.tar.xz' | sha256sum -c - && \
    tar -xf git-2.46.0.tar.xz && \
    make -C git-2.46.0 -j4 prefix=/usr NO_GETTEXT=YesPlease NO_TCLTK=YesPlease \
        NO_CURL=YesPlease NO_EXPAT=YesPlease NO_OPENSSL=YesPlease NO_PERL=YesPlease install
