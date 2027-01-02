// The platform team's part: hub network, the private DNS zone for vaults and who is linked to it.
targetScope = 'resourceGroup'

param location string = resourceGroup().location
param signInNetworkId string
param releasePipelinePrincipalId string

resource hub 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: 'vnet-hub-prod'
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [ '10.0.0.0/16' ]
    }
    subnets: [
      {
        name: 'snet-shared-services'
        properties: {
          addressPrefix: '10.0.1.0/24'
        }
      }
    ]
  }
}

resource toSignIn 'Microsoft.Network/virtualNetworks/virtualNetworkPeerings@2024-05-01' = {
  parent: hub
  name: 'peer-hub-to-signin'
  properties: {
    remoteVirtualNetwork: {
      id: signInNetworkId
    }
    allowVirtualNetworkAccess: true
  }
}

resource vaultZone 'Microsoft.Network/privateDnsZones@2024-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
}

resource hubLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01' = {
  parent: vaultZone
  name: 'link-hub'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: hub.id
    }
    registrationEnabled: false
  }
}

module pipelineRights 'pipeline-rights.bicep' = {
  name: 'release-pipeline-rights'
  scope: subscription()
  params: {
    principalId: releasePipelinePrincipalId
  }
}
