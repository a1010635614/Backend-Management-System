import { defineStore } from 'pinia'
import { ref } from 'vue'
import { http, errorMessage } from '../lib/http'
import type { Category, Page, Post, Tag } from '../lib/types'

export const useArticleStore = defineStore('articles', () => {
  const posts = ref<Post[]>([]), total = ref(0), loading = ref(false), error = ref('')
  const categories = ref<Category[]>([]), categoryError=ref('')
  const tags=ref<Tag[]>([]),tagError=ref('')
  let tagRevision=0
  let revision = 0
  async function load(page = 1, q = '', category = '', category_slug = '', tag = '') {
    const request = ++revision
    loading.value = true; error.value = ''
    try {
      const { data } = await http.get<Page<Post>>('/posts', { params: { page, page_size: 9, q, category, category_slug, tag } })
      if (request === revision) { posts.value = data.items; total.value = data.total }
    } catch (e) { if (request === revision) error.value = errorMessage(e) }
    finally { if (request === revision) loading.value = false }
  }
  async function loadCategories() {
    try { categories.value = (await http.get<Category[]>('/categories')).data;categoryError.value='' } catch { categoryError.value='分类暂不可用，文章仍可阅读。' }
  }
  async function loadTags(){
    const request=++tagRevision
    try{const {data}=await http.get<Tag[]>('/tags');if(request===tagRevision){tags.value=data;tagError.value=''}}
    catch{if(request===tagRevision)tagError.value='标签暂不可用，文章仍可阅读。'}
  }
  return { tags,tagError,loadTags,posts, total, loading, error, categories, categoryError, load, loadCategories }
})
