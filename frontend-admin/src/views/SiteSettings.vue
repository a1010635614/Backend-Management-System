<script setup lang="ts">
import {computed,onMounted,reactive,ref} from 'vue'
import {ElMessage} from 'element-plus'
import {http,errorMessage} from '../lib/http'
import {renderMarkdown} from '../lib/markdown'
import type {SiteConfig} from '../lib/types'
const settings=reactive({site_title:'',site_subtitle:'',announcement:'',icp_number:'',footer_links:[] as {name:string;url:string}[],about_markdown:''})
const loading=ref(true),saving=ref(false),error=ref('')
const html=computed(()=>renderMarkdown(settings.about_markdown))
const footerLinks=computed(()=>settings.footer_links)
function addLink(){if(settings.footer_links.length<20)settings.footer_links.push({name:'',url:''})}
function removeLink(index:number){settings.footer_links.splice(index,1)}
function assign(data:SiteConfig){for(const key of ['site_title','site_subtitle','announcement','icp_number','about_markdown'] as const)settings[key]=data[key]||'';settings.footer_links=data.footer_links.map(item=>({...item}))}
async function load(){try{const {data}=await http.get<SiteConfig>('/admin/site/config');assign(data)}catch(failure){error.value=errorMessage(failure)}finally{loading.value=false}}
async function save(){
  if(saving.value||loading.value)return
  saving.value=true;error.value=''
  try{const {data}=await http.put<SiteConfig>('/admin/site/config',{...settings,footer_links:settings.footer_links.map(item=>({...item}))});assign(data);ElMessage.success('站点设置已保存')}
  catch(failure){error.value=errorMessage(failure)}finally{saving.value=false}
}
onMounted(()=>void load())
</script>
<template>
<section v-loading="loading">
<div class="page-heading">
<div>
<h1>站点设置</h1>
<p>设置公开站点信息；留空标题将使用默认值。</p>
</div>
</div>
<el-alert v-if="error" :title="error" type="error" :closable="false"/>
<el-form label-position="top" :disabled="saving||loading" @submit.prevent="save">
<el-card shadow="never">
<el-form-item label="站点标题">
<el-input v-model="settings.site_title" aria-label="站点标题" maxlength="120"/>
</el-form-item>
<el-form-item label="站点副标题">
<el-input v-model="settings.site_subtitle" aria-label="站点副标题" maxlength="300"/>
</el-form-item>
<el-form-item label="顶部公告">
<el-input v-model="settings.announcement" aria-label="顶部公告" maxlength="1000"/>
</el-form-item>
<el-form-item label="备案号">
<el-input v-model="settings.icp_number" aria-label="备案号" maxlength="100"/>
</el-form-item>
<el-form-item label="页脚链接">
<div class="footer-links-editor">
<template v-for="(entry,position) in footerLinks" :key="position">
<div class="footer-link-row">
<el-input v-model="entry.name" :aria-label="'链接名称'+(position+1)" maxlength="60" placeholder="链接名称" />
<el-input v-model="entry.url" :aria-label="'链接地址'+(position+1)" maxlength="2048" placeholder="完整 HTTP/HTTPS 地址" />
<el-button :aria-label="'移除链接'+(position+1)" :disabled="saving" @click="removeLink(position)">移除</el-button>
</div>
</template>
<el-button :disabled="footerLinks.length>=20||saving" @click="addLink">添加链接</el-button>
<p class="editor-help">最多20条；名称最多60字，地址最多2048字符，仅支持完整 HTTP/HTTPS 地址。</p>
</div>
</el-form-item>
</el-card>
<div class="editor-grid">
<el-card shadow="never">
<el-form-item label="关于页 Markdown">
<el-input v-model="settings.about_markdown" aria-label="关于页 Markdown" type="textarea" :autosize="{minRows:12,maxRows:30}" maxlength="200000"/>
</el-form-item>
</el-card>
<el-card shadow="never">
<template #header>关于页预览</template>
<div class="markdown-body" data-testid="about-preview" v-html="html">
</div>
</el-card>
</div>
<el-button native-type="submit" type="primary" :loading="saving" :disabled="loading||saving">保存站点设置</el-button>
</el-form>
</section>
</template>
