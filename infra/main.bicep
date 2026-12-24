targetScope = 'subscription'

@minLength(3)
@maxLength(16)
@description('Short project name: lowercase letters and digits only. Resource names are <abbr>-<projectName>-<environmentType>, so it must be globally unique.')
param projectName string

@allowed(['dev', 'tst', 'prd'])
@description('Environment type used as the resource name suffix.')
param environmentType string

@description('azd environment name. Used only for the azd-env-name tag.')
param environmentName string

@minLength(1)
@description('Azure region for all resources. The models below must be available there.')
param location string

@description('Object ID of the signed-in user. azd sets this automatically.')
param principalId string

@description('Optional tags your organization requires.')
param tags object = {}

@description('Optional tag that your organization\'s Azure Policy accepts as an exemption, e.g. SecurityControl. Empty = no tag.')
param policyExemptionTagName string = ''
param policyExemptionTagValue string = ''

@description('Public IP of the machine running the setup scripts. The preprovision hook sets it.')
param clientIpAddress string = ''

@allowed(['true', 'false'])
@description('Opt-in: \'true\' opens the storage firewall to all networks. Leave \'false\' unless your IP is unpredictable.')
param storagePublicAccess string = 'false'

param agentModel object
param knowledgeBaseModel object
param embeddingModel object
param searchApiVersion string

var name = toLower('${projectName}-${environmentType}')
var exemptionTag = empty(policyExemptionTagName) ? {} : { '${policyExemptionTagName}': policyExemptionTagValue }
var allTags = union(tags, exemptionTag, { 'azd-env-name': environmentName })

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${name}'
  location: location
  tags: allTags
}

module resources 'resources.bicep' = {
  name: 'resources'
  scope: rg
  params: {
    name: name
    location: location
    principalId: principalId
    tags: allTags
    agentModel: agentModel
    knowledgeBaseModel: knowledgeBaseModel
    embeddingModel: embeddingModel
    searchApiVersion: searchApiVersion
    containerNames: map(loadJsonContent('../data/knowledge_sources.json'), source => source.name)
    knowledgeBaseNames: map(loadJsonContent('../data/knowledge_bases.json'), kb => kb.name)
    clientIpAddress: clientIpAddress
    storagePublicAccess: storagePublicAccess == 'true'
  }
}

// azd saves these outputs to .azure/<env>/.env; the scripts read them from there.
output AZURE_RESOURCE_GROUP string = rg.name
output STORAGE_ACCOUNT_RESOURCE_ID string = resources.outputs.storageResourceId
output STORAGE_BLOB_ENDPOINT string = resources.outputs.storageBlobEndpoint
output SEARCH_ENDPOINT string = resources.outputs.searchEndpoint
output SEARCH_API_VERSION string = searchApiVersion
output FOUNDRY_ENDPOINT string = resources.outputs.foundryEndpoint
output PROJECT_ENDPOINT string = resources.outputs.projectEndpoint
output AGENT_DEPLOYMENT string = agentModel.name
output KB_CHAT_DEPLOYMENT string = knowledgeBaseModel.name
output KB_CHAT_MODEL string = knowledgeBaseModel.name
output EMBEDDING_DEPLOYMENT string = embeddingModel.name
output EMBEDDING_MODEL string = embeddingModel.name
