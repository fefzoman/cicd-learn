ARG BASE=python@sha256:73aa5faee130c60da030e105ec971ccf57473fbd22ce73bd6fc9ba99a40b838d
FROM ${BASE} AS check
WORKDIR /app
COPY labs/reader.py labs/fixtures/good.txt ./
RUN python reader.py good.txt

FROM ${BASE}
WORKDIR /app
COPY --from=check /app/reader.py /app/good.txt ./
COPY labs/serve.py ./
USER 65532:65532
ENTRYPOINT ["python", "/app/reader.py"]
CMD ["/app/good.txt"]
