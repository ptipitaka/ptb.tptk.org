<script setup lang="ts">
import DefaultTheme from 'vitepress/theme'
import { onContentUpdated } from 'vitepress'
import { nextTick } from 'vue'
import SearchHybridPanel from './components/SearchHybridPanel.vue'

const Layout = DefaultTheme.Layout

function syncOutlineLead() {
  const leadIds = new Set(
    [...document.querySelectorAll('.VPDoc h2.ptb-h-lead')]
      .map((el) => el.id)
      .filter(Boolean),
  )
  const expand = document.querySelector('.VPDoc h2.ptb-h-expand')
  const expandId = expand instanceof HTMLElement ? expand.id : ''

  document.querySelectorAll<HTMLAnchorElement>('.outline-link').forEach((link) => {
    const href = link.getAttribute('href') || ''
    const id = decodeURIComponent(href.split('#')[1] || '')
    link.classList.toggle('ptb-outline-lead', leadIds.has(id))

    const item = link.parentElement
    const nested = item?.querySelector(':scope > .VPDocOutlineItem.nested')
    if (nested) {
      nested.classList.toggle('ptb-outline-flat', Boolean(expandId) && id === expandId)
    }
  })
}

onContentUpdated(() => {
  nextTick(() => {
    syncOutlineLead()
    requestAnimationFrame(syncOutlineLead)
  })
})
</script>

<template>
  <Layout />
  <SearchHybridPanel />
</template>
