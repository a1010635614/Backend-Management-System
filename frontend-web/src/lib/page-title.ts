import {watch} from 'vue'
import type {Pinia} from 'pinia'
import type {Router} from 'vue-router'
import {useSiteStore} from '../stores/site'
export function installPageTitles(router:Router,pinia:Pinia){
  const site=useSiteStore(pinia)
  const remove=router.afterEach((to,from,failure)=>{if(!failure&&(to.path!==from.path||!from.name))site.pageTitle=String(to.meta.title||'日常与远方')})
  const stop=watch(()=>[site.pageTitle,site.config.site_title],()=>{document.title=`${site.pageTitle} - ${site.config.site_title}`},{immediate:true})
  return ()=>{remove();stop()}
}
export function setArticleTitle(router:Router,title:string,expectedPath:string){if(router.currentRoute.value.path===expectedPath)useSiteStore().pageTitle=title}
