<template>
  <div class="app">
    <!-- Toast notifications -->
    <div v-if="toast.message" :class="['toast', toast.type]">
      {{ toast.message }}
    </div>

    <!-- Header -->
    <header class="header">
      <h1>HITL Document Extraction</h1>
      <div class="header-actions">
        <select v-model="selectedDocId" @change="loadDocument" class="doc-selector">
          <option value="">Select a document...</option>
          <option v-for="doc in documents" :key="doc.id" :value="doc.id">
            {{ doc.name }}
          </option>
        </select>
        <button @click="refreshMetrics" class="btn btn-secondary">
          Refresh Metrics
        </button>
        <button @click="trainV1" class="btn btn-primary" :disabled="training">
          {{ training ? 'Training...' : 'Train (v1)' }}
        </button>
      </div>
    </header>

    <!-- Add Document Section -->
    <div class="add-document-section">
      <div class="section-header" @click="showAddForm = !showAddForm">
        <h2>{{ showAddForm ? '▼' : '▶' }} Add New Document</h2>
      </div>
      
      <div v-if="showAddForm" class="add-document-form">
        <div class="form-group">
          <label>Document Name</label>
          <input 
            v-model="newDoc.name" 
            type="text" 
            placeholder="invoice_001.pdf"
          />
        </div>

        <div class="form-group">
          <label>
            Document Content
            <input 
              type="file" 
              accept=".txt" 
              @change="handleFileUpload" 
              class="file-input"
            />
          </label>
          <textarea 
            v-model="newDoc.content" 
            rows="6"
            placeholder="Invoice #12345 dated 2024-01-15 for $1,250.00 from Acme Corp..."
          ></textarea>
        </div>

        <div class="form-actions">
          <button @click="createNewDocument" class="btn btn-primary" :disabled="creating || !newDoc.name || !newDoc.content">
            {{ creating ? 'Creating...' : 'Create Document' }}
          </button>
          <button @click="clearForm" class="btn btn-secondary">
            Clear
          </button>
        </div>
      </div>
    </div>

    <!-- Empty state -->
    <div v-if="documents.length === 0 && !showAddForm" class="empty-state">
      <h2>No Documents Found</h2>
      <p>Create a document using the form above or the backend API</p>
      <button @click="loadDocuments" class="btn btn-secondary">Refresh</button>
    </div>

    <!-- Main content -->
    <div v-else-if="currentDoc" class="main-content">
      <!-- Left panel: Document content -->
      <div class="panel left-panel">
        <h2>Document Content</h2>
        <div class="document-name">{{ currentDoc.name }}</div>
        <div class="content-box">{{ currentDoc.content_text }}</div>
      </div>

      <!-- Right panel: Extracted fields -->
      <div class="panel right-panel">
        <h2>Extracted Fields</h2>
        
        <div class="form-group">
          <label>Annotator</label>
          <input v-model="annotator" type="text" placeholder="your.email@example.com" />
        </div>

        <div v-for="field in fields" :key="field.name" class="form-group">
          <label>
            {{ field.label }}
            <span class="badge badge-version">{{ field.modelVersion }}</span>
            <span class="badge badge-confidence" :class="getConfidenceClass(field.confidence)">
              {{ (field.confidence * 100).toFixed(0) }}%
            </span>
          </label>
          <input 
            v-model="field.value" 
            type="text" 
            :placeholder="field.label"
            @input="field.changed = field.value !== field.original"
          />
          <span v-if="field.changed" class="changed-indicator">Modified</span>
        </div>

        <div class="form-actions">
          <button @click="saveCorrections" class="btn btn-primary" :disabled="saving">
            {{ saving ? 'Saving...' : 'Save Corrections' }}
          </button>
          <div class="time-info">Time: {{ timeSpent }}s</div>
        </div>
      </div>
    </div>

    <!-- Metrics panel -->
    <div v-if="metrics && documents.length > 0" class="metrics-panel">
      <h3>Evaluation Metrics</h3>
      <div class="metrics-grid">
        <div class="metric">
          <div class="metric-label">Documents</div>
          <div class="metric-value">{{ metrics.num_documents }}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Corrections</div>
          <div class="metric-value">{{ metrics.num_corrections }}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Avg Time (s)</div>
          <div class="metric-value">{{ (metrics.avg_time_per_correction_ms / 1000).toFixed(1) }}</div>
        </div>
        <div class="metric">
          <div class="metric-label">F1 (v0)</div>
          <div class="metric-value">{{ (metrics.f1_v0 * 100).toFixed(1) }}%</div>
        </div>
        <div class="metric">
          <div class="metric-label">F1 (v1)</div>
          <div class="metric-value highlight">{{ (metrics.f1_v1 * 100).toFixed(1) }}%</div>
        </div>
        <div class="metric">
          <div class="metric-label">Delta F1</div>
          <div class="metric-value" :class="metrics.delta_f1 > 0 ? 'positive' : ''">
            {{ metrics.delta_f1 > 0 ? '+' : '' }}{{ (metrics.delta_f1 * 100).toFixed(1) }}%
          </div>
        </div>
        <div class="metric">
          <div class="metric-label">Auto-Accept Rate</div>
          <div class="metric-value">{{ (metrics.auto_accept_rate_after_v1 * 100).toFixed(1) }}%</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getDocuments, getDocument, createDocument, saveCorrections as apiSaveCorrections, trainModel, getMetrics } from './api.js'

const documents = ref([])
const selectedDocId = ref('')
const currentDoc = ref(null)
const annotator = ref('anonymous')
const docLoadedAt = ref(0)
const saving = ref(false)
const training = ref(false)
const creating = ref(false)
const showAddForm = ref(false)
const toast = ref({ message: '', type: '' })
const metrics = ref(null)

const newDoc = ref({
  name: '',
  content: ''
})

const fields = ref([
  { name: 'invoice_number', label: 'Invoice Number', value: '', original: '', modelVersion: '', confidence: 0, changed: false },
  { name: 'date', label: 'Date', value: '', original: '', modelVersion: '', confidence: 0, changed: false },
  { name: 'total_amount', label: 'Total Amount', value: '', original: '', modelVersion: '', confidence: 0, changed: false },
  { name: 'vendor_name', label: 'Vendor Name', value: '', original: '', modelVersion: '', confidence: 0, changed: false }
])

const timeSpent = computed(() => {
  if (!docLoadedAt.value) return 0
  return Math.floor((Date.now() - docLoadedAt.value) / 1000)
})

onMounted(async () => {
  await loadDocuments()
  await refreshMetrics()
})

async function loadDocuments() {
  try {
    documents.value = await getDocuments()
  } catch (error) {
    showToast(`Error loading documents: ${error.message}`, 'error')
  }
}

async function loadDocument() {
  if (!selectedDocId.value) return
  
  try {
    currentDoc.value = await getDocument(selectedDocId.value)
    docLoadedAt.value = Date.now()
    
    // Populate fields from latest predictions
    fields.value.forEach(field => {
      const pred = currentDoc.value.latest_predictions.find(p => p.field_name === field.name)
      if (pred) {
        field.value = pred.value
        field.original = pred.value
        field.modelVersion = pred.model_version
        field.confidence = pred.confidence
        field.changed = false
      }
    })
  } catch (error) {
    showToast(`Error loading document: ${error.message}`, 'error')
  }
}

async function saveCorrections() {
  const changedFields = fields.value.filter(f => f.changed)
  
  if (changedFields.length === 0) {
    showToast('No changes to save', 'info')
    return
  }
  
  saving.value = true
  try {
    const corrections = changedFields.map(f => ({
      field_name: f.name,
      corrected_value: f.value
    }))
    
    const timeSpentMs = Date.now() - docLoadedAt.value
    
    const result = await apiSaveCorrections(selectedDocId.value, {
      annotator: annotator.value || 'anonymous',
      time_spent_ms: timeSpentMs,
      corrections
    })
    
    showToast(`Saved ${result.saved} correction(s)`, 'success')
    
    // Reload document and reset timer
    await loadDocument()
  } catch (error) {
    showToast(`Error saving: ${error.message}`, 'error')
  } finally {
    saving.value = false
  }
}

async function trainV1() {
  training.value = true
  try {
    const result = await trainModel()
    showToast(`Training complete! Processed ${result.documents_processed} doc(s), created ${result.predictions_created} predictions`, 'success')
    
    // Reload current document and metrics
    if (selectedDocId.value) {
      await loadDocument()
    }
    await refreshMetrics()
  } catch (error) {
    showToast(`Training error: ${error.message}`, 'error')
  } finally {
    training.value = false
  }
}

async function refreshMetrics() {
  try {
    metrics.value = await getMetrics()
  } catch (error) {
    console.error('Error loading metrics:', error)
  }
}

function getConfidenceClass(confidence) {
  if (confidence >= 0.9) return 'high'
  if (confidence >= 0.7) return 'medium'
  return 'low'
}

async function createNewDocument() {
  if (!newDoc.value.name || !newDoc.value.content) {
    showToast('Please fill in both name and content', 'error')
    return
  }
  
  creating.value = true
  try {
    const result = await createDocument({
      name: newDoc.value.name,
      content_text: newDoc.value.content
    })
    
    showToast(`Document created successfully (ID: ${result.id})`, 'success')
    
    // Refresh documents list
    await loadDocuments()
    
    // Auto-select the new document
    selectedDocId.value = result.id
    await loadDocument()
    
    // Clear form and collapse
    clearForm()
    showAddForm.value = false
  } catch (error) {
    showToast(`Error creating document: ${error.message}`, 'error')
  } finally {
    creating.value = false
  }
}

function handleFileUpload(event) {
  const file = event.target.files[0]
  if (!file) return
  
  const reader = new FileReader()
  reader.onload = (e) => {
    newDoc.value.content = e.target.result
    if (!newDoc.value.name) {
      newDoc.value.name = file.name
    }
  }
  reader.readAsText(file)
}

function clearForm() {
  newDoc.value = {
    name: '',
    content: ''
  }
  // Reset file input
  const fileInput = document.querySelector('.file-input')
  if (fileInput) fileInput.value = ''
}

function showToast(message, type = 'info') {
  toast.value = { message, type }
  setTimeout(() => {
    toast.value = { message: '', type: '' }
  }, 4000)
}
</script>

