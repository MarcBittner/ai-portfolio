# ci-tools: node dotnet
# The store tests also run against the Azure Storage emulator, with an account made up for this run.
key=$(head -c 32 /dev/urandom | base64)
ci_container 10000 "nc -z 127.0.0.1 10000" -e "AZURITE_ACCOUNTS=desk:$key" \
  mcr.microsoft.com/azure-storage/azurite azurite-blob --blobHost 0.0.0.0
export BLOB_TEST_CONNECTION="DefaultEndpointsProtocol=http;AccountName=desk;AccountKey=$key;BlobEndpoint=http://127.0.0.1:$CI_PORT/desk"
ci_default
