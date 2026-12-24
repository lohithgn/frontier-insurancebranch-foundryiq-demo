@minLength(3)
param name string
param location string
param principalId string
param tags object
param agentModel object
param knowledgeBaseModel object
param embeddingModel object
param searchApiVersion string
param containerNames array
param knowledgeBaseNames array
@description('Public IP of the machine running the setup scripts; the only address allowed through the storage firewall.')
param clientIpAddress string
@description('true = allow any network (for clients whose IP is unpredictable, e.g. VPN or Global Secure Access). Entra ID + RBAC still required.')
param storagePublicAccess bool

// ---------- Storage: one blob container per knowledge source ----------

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'st${replace(name, '-', '')}'
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
    // Firewall: deny by default; allow only your machine (for the upload) and the Search service.
    publicNetworkAccess: 'Enabled'
    networkAcls: {
      defaultAction: storagePublicAccess ? 'Allow' : 'Deny'
      bypass: 'AzureServices'
      ipRules: empty(clientIpAddress) ? [] : [{ value: clientIpAddress, action: 'Allow' }]
      resourceAccessRules: [{ tenantId: tenant().tenantId, resourceId: search.id }]
    }
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource containers 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [for container in containerNames: {
  parent: blobService
  name: container
}]

// ---------- Azure AI Search (hosts the Foundry IQ knowledge sources and bases) ----------

resource search 'Microsoft.Search/searchServices@2025-05-01' = {
  name: 'srch-${name}'
  location: location
  tags: tags
  sku: { name: 'basic' }
  identity: { type: 'SystemAssigned' }
  properties: {
    semanticSearch: 'standard'
    authOptions: { aadOrApiKey: { aadAuthFailureMode: 'http401WithBearerChallenge' } }
  }
}

var searchEndpoint = 'https://${search.name}.search.windows.net'

// ---------- Microsoft Foundry account, project and models ----------

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: 'aif-${name}'
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  properties: {
    allowProjectManagement: true
    customSubDomainName: 'aif-${name}'
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled' // required on update; access still needs Entra ID + RBAC
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: foundry
  name: 'proj-${name}'
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// Deployed one at a time; parallel deployments on one account conflict.
@batchSize(1)
resource deployments 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [for model in [agentModel, knowledgeBaseModel, embeddingModel]: {
  parent: foundry
  name: model.name
  sku: { name: 'GlobalStandard', capacity: model.capacity }
  properties: {
    model: { format: 'OpenAI', name: model.name, version: model.version }
  }
  dependsOn: [project]
}]

// One project connection per knowledge base; the agents use it as their MCP tool.
// ProjectManagedIdentity works but is missing from the published schema (warning BCP036).
resource connections 'Microsoft.CognitiveServices/accounts/projects/connections@2025-10-01-preview' = [for kb in knowledgeBaseNames: {
  parent: project
  name: 'conn-${kb}'
  properties: {
    authType: 'ProjectManagedIdentity'
    category: 'RemoteTool'
    target: '${searchEndpoint}/knowledgebases/${kb}/mcp?api-version=${searchApiVersion}'
    isSharedToAll: true
    audience: 'https://search.azure.com/'
    metadata: { ApiType: 'Azure' }
  }
}]

// ---------- Role assignments (keyless: everything uses Entra ID) ----------

var roles = {
  storageBlobDataReader: '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
  storageBlobDataContributor: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  searchIndexDataReader: '1407120a-92aa-4202-b7e9-c0e197c71c8f'
  searchIndexDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  cognitiveServicesUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
  azureAIProjectManager: 'eadc314b-1a2d-4efa-be10-5d325db5065e'
}

// You: upload documents, manage Search content and build agents.
resource youStorage 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, principalId, roles.storageBlobDataContributor)
  scope: storage
  properties: {
    principalId: principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataContributor)
  }
}

resource youSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for role in [roles.searchServiceContributor, roles.searchIndexDataContributor]: {
  name: guid(search.id, principalId, role)
  scope: search
  properties: {
    principalId: principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role)
  }
}]

resource youFoundry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundry.id, principalId, roles.azureAIProjectManager)
  scope: foundry
  properties: {
    principalId: principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.azureAIProjectManager)
  }
}

// Search: read the documents and call the embedding and chat models.
resource searchStorage 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, search.id, roles.storageBlobDataReader)
  scope: storage
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataReader)
  }
}

resource searchFoundry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(foundry.id, search.id, roles.cognitiveServicesUser)
  scope: foundry
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesUser)
  }
}

// Foundry project: query the knowledge bases on behalf of the agents.
resource projectSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(search.id, project.id, roles.searchIndexDataReader)
  scope: search
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexDataReader)
  }
}

output storageResourceId string = storage.id
output storageBlobEndpoint string = storage.properties.primaryEndpoints.blob
output searchEndpoint string = searchEndpoint
output foundryEndpoint string = 'https://${foundry.name}.services.ai.azure.com'
output projectEndpoint string = 'https://${foundry.name}.services.ai.azure.com/api/projects/${project.name}'
