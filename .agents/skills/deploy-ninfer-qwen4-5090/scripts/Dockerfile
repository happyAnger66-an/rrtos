FROM adas-img.nioint.com/r-lab/blackwell-amd64:latest
RUN sed -i -E 's@http://(archive|security).ubuntu.com/ubuntu/?@https://mirrors.aliyun.com/ubuntu/@g' /etc/apt/sources.list.d/ubuntu.sources && \
    apt-get -o Acquire::Retries=2 update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ninja-build libjpeg-dev libavformat-dev libavcodec-dev libavutil-dev libswscale-dev libhwloc-dev liburing-dev libcurl4-openssl-dev pkg-config
WORKDIR /work/src
ENTRYPOINT ["/bin/bash"]
