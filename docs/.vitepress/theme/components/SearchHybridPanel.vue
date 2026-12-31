<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

interface SearchHit {
  url: string
  title: string
  text: string
  score: number
}

const SEARCH_API =
  import.meta.env.VITE_CHAT_API_URL ?? 'https://ptb-chat.polished-frost-545c.workers.dev'
const SEMANTIC_SCORE_THRESHOLD = 0.5

const lexicalOn = ref(true)
const semanticOn = ref(false)
const hits = ref<SearchHit[]>([])
const searchOpen = ref(false)
const detailedList = ref(false)
const barEl = ref<HTMLElement | null>(null)
const shellEl = ref<HTMLElement | null>(null)

let observer: MutationObserver | null = null
let inputEl: HTMLInputElement | null = null
let detailButton: HTMLButtonElement | null = null
let timer = 0
let searchSeq = 0

const showHits = computed(() => searchOpen.value && hits.value.length > 0)

function applyLexicalVisibility() {
  const box = document.querySelector('.VPLocalSearchBox')
  box?.classList.toggle('ptb-hide-lexical', searchOpen.value)
}

function selectLexical() {
  if (lexicalOn.value) return
  lexicalOn.value = true
  semanticOn.value = false
  void runSearch()
}

function selectSemantic() {
  if (semanticOn.value) return
  semanticOn.value = true
  lexicalOn.value = false
  void runSearch()
}

function detachInput() {
  if (!inputEl) return
  inputEl.removeEventListener('input', onInput)
  inputEl = null
}

function syncDetailedList() {
  const button = document.querySelector<HTMLButtonElement>(
    '.VPLocalSearchBox .toggle-layout-button',
  )
  detailedList.value = Boolean(button?.classList.contains('detailed-list'))
}

function onDetailClick() {
  void nextTick(() => syncDetailedList())
}

function detachDetailButton() {
  if (!detailButton) return
  detailButton.removeEventListener('click', onDetailClick)
  detailButton = null
}

function attachDetailButton() {
  const button = document.querySelector<HTMLButtonElement>(
    '.VPLocalSearchBox .toggle-layout-button',
  )
  if (button === detailButton) {
    syncDetailedList()
    return
  }
  detachDetailButton()
  detailButton = button
  detailButton?.addEventListener('click', onDetailClick)
  syncDetailedList()
}

function searchBoxOpen() {
  return Boolean(document.querySelector('.VPLocalSearchBox'))
}

function attachSearch() {
  const box = document.querySelector<HTMLElement>('.VPLocalSearchBox')
  const bar = box?.querySelector<HTMLElement>('.search-bar') ?? null
  const shell = box?.querySelector<HTMLElement>('.shell') ?? null
  const input = document.querySelector<HTMLInputElement>('#localsearch-input')
  searchOpen.value = Boolean(box && bar && shell && input)
  barEl.value = bar
  shellEl.value = shell
  applyLexicalVisibility()
  attachDetailButton()
  void nextTick(() => placePanels())

  if (input === inputEl) return
  detachInput()
  hits.value = []
  if (!input) return
  inputEl = input
  inputEl.addEventListener('input', onInput)
  void runSearch()
}

function placePanels() {
  const bar = barEl.value
  const shell = shellEl.value
  if (!bar || !shell) return

  const modes = bar.querySelector('.ptb-search-modes')
  const actions = bar.querySelector('.search-actions:not(.before)')
  if (modes && actions && modes.nextElementSibling !== actions) {
    bar.insertBefore(modes, actions)
  }

  const hitsEl = shell.querySelector('.ptb-vector-results')
  const results = shell.querySelector('ul.results:not(.ptb-vector-results)')
  if (hitsEl && results && results.nextElementSibling !== hitsEl) {
    results.after(hitsEl)
  }
}

function onInput() {
  window.clearTimeout(timer)
  timer = window.setTimeout(() => {
    void runSearch()
  }, 200)
}

function isLowScoreHit(hit: SearchHit) {
  return semanticOn.value && hit.score < SEMANTIC_SCORE_THRESHOLD
}

function closeSearch() {
  hits.value = []
  searchOpen.value = false
  document
    .querySelector<HTMLButtonElement>('.VPLocalSearchBox .back-button')
    ?.click()
}

async function runSearch() {
  const query = inputEl?.value ?? ''
  if (!query.trim()) {
    hits.value = []
    return
  }
  const seq = ++searchSeq
  try {
    const response = await fetch(`${SEARCH_API}/api/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        mode: semanticOn.value ? 'semantic' : 'keyword',
      }),
    })
    if (!response.ok) throw new Error(String(response.status))
    const data = (await response.json()) as { hits?: SearchHit[] }
    if (seq !== searchSeq) return
    hits.value = (data.hits ?? []).filter((hit) => hit.url && hit.title)
  } catch {
    if (seq !== searchSeq) return
    hits.value = []
  }
}

function onDomChange() {
  const open = searchBoxOpen()
  if (open === Boolean(inputEl) && open === searchOpen.value) return
  attachSearch()
}

watch([lexicalOn, semanticOn, searchOpen, showHits, detailedList], () => {
  applyLexicalVisibility()
  void nextTick(() => placePanels())
})

onMounted(() => {
  observer = new MutationObserver(() => onDomChange())
  observer.observe(document.body, { childList: true, subtree: true })
  attachSearch()
})

onUnmounted(() => {
  observer?.disconnect()
  detachInput()
  detachDetailButton()
  window.clearTimeout(timer)
  document.querySelector('.VPLocalSearchBox')?.classList.remove('ptb-hide-lexical')
})
</script>

<template>
  <Teleport v-if="barEl" :to="barEl">
    <div class="ptb-search-modes" role="group" aria-label="โหมดค้นหา">
      <button
        type="button"
        class="ptb-search-mode"
        data-mode="lexical"
        :aria-pressed="lexicalOn ? 'true' : 'false'"
        @click.stop="selectLexical"
      >
        ตรงคำ
      </button>
      <button
        type="button"
        class="ptb-search-mode"
        data-mode="semantic"
        :aria-pressed="semanticOn ? 'true' : 'false'"
        @click.stop="selectSemantic"
      >
        ความหมาย
      </button>
    </div>
  </Teleport>

  <Teleport v-if="shellEl" :to="shellEl">
    <ul
      v-if="showHits"
      class="results ptb-vector-results"
      aria-label="ผลการค้นหา"
    >
      <li
        v-for="(hit, index) in hits"
        :key="hit.url + hit.title"
      >
        <a
          class="result"
          :class="{ selected: index === 0 }"
          :href="hit.url"
          @click="closeSearch"
        >
          <div>
            <div class="titles">
              <span class="title-icon">#</span>
              <span class="title main">
                <span class="text">{{ hit.title }}</span>
              </span>
              <span
                v-if="isLowScoreHit(hit)"
                class="ptb-low-score-badge"
              >
                คะแนนต่ำ
              </span>
            </div>
            <div v-if="detailedList" class="excerpt-wrapper">
              <div v-if="hit.text" class="excerpt" inert>
                <div class="vp-doc">{{ hit.text }}</div>
              </div>
              <div class="excerpt-gradient-bottom" />
              <div class="excerpt-gradient-top" />
            </div>
          </div>
        </a>
      </li>
    </ul>
  </Teleport>
</template>
