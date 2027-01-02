// The platform team's part: hub network, the private DNS zone for vaults and who is linked to it.
targetScope = 'resourceGroup'

param location string = resourceGroup().location
param signInNetworkId string
param releasePipelinePrincipalId string
param devCenterProjectId string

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
      {
        name: 'snet-build-agents'
        properties: {
          addressPrefix: '10.0.2.0/24'
          delegations: [
            {
              name: 'agents'
              properties: {
                serviceName: 'Microsoft.DevOpsInfrastructure/pools'
              }
            }
          ]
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

resource signInLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01' = {
  parent: vaultZone
  name: 'link-signin'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: signInNetworkId
    }
    registrationEnabled: false
  }
}

// Release agents inside the network, instead of Microsoft's own machines.
resource agents 'Microsoft.DevOpsInfrastructure/pools@2024-10-19' = {
  name: 'pool-signin-release'
  location: location
  properties: {
    maximumConcurrency: 1
    devCenterProjectResourceId: devCenterProjectId
    organizationProfile: {
      kind: 'AzureDevOps'
      organizations: [
        {
          url: 'https://dev.azure.com/made-up-organisation'
        }
      ]
    }
    agentProfile: {
      kind: 'Stateless'
    }
    fabricProfile: {
      kind: 'Vmss'
      sku: {
        name: 'Standard_D2ads_v5'
      }
      images: [
        {
          wellKnownImageName: 'ubuntu-24.04/latest'
        }
      ]
      networkProfile: {
        subnetId: '${hub.id}/subnets/snet-build-agents'
      }
    }
  }
}

// Lets the release pipeline write the endpoint's record into this zone.
resource zoneRights 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: vaultZone
  name: guid(vaultZone.id, releasePipelinePrincipalId, 'dns-records')
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'b12aa53e-6015-4669-85d0-8515ebb3ae7f')
    principalId: releasePipelinePrincipalId
    principalType: 'ServicePrincipal'
  }
}

module pipelineRights 'pipeline-rights.bicep' = {
  name: 'release-pipeline-rights'
  scope: resourceGroup('rg-signin-prod')
  params: {
    principalId: releasePipelinePrincipalId
  }
}
