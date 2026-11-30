export type Role = 'admin' | 'editor' | 'viewer'
export interface PublicAuthor { nickname: string; avatar_asset_id: string | null; bio: string | null }
export interface User { id: number; email: string; role: Role; permissions: string[]; nickname: string | null; avatar_asset_id: string | null; bio: string | null }
export interface ProfileInput { nickname?: string | null; avatar_asset_id?: string | null; bio?: string | null }
export interface Attachment { id: string; filename: string; contentType: string; size: number; url: string }
export interface NeighborPost {id:number;title:string}
export interface Tag {id:number;name:string;slug:string;count?:number}
export interface Post { tags?:Tag[]; is_pinned?:boolean; id: number; title: string; summary: string; category: string; category_id?: number|null; category_slug?: string|null; cover_asset_id?: string|null; reading_time_minutes?: number; status: 'draft' | 'published'; readMinutes: number; views: number; likes: number; likes_count?: number; createdAt: string; updatedAt: string; content?: string; attachments?: Attachment[]; author?: PublicAuthor; prev_post?: NeighborPost|null; next_post?: NeighborPost|null }
export interface Category {id:number;name:string;slug:string;count:number;sort_order:number}
export interface ArchivePost {id:number;title:string;category:string;category_slug:string|null;created_at:string}
export interface SiteConfig {site_title:string;site_subtitle:string;announcement:string|null;icp_number:string|null;footer_links:{name:string;url:string}[];about_markdown:string|null}
export interface TocItem {id:string;text:string;level:2|3}
export interface Page<T> { items: T[]; total: number; page: number; pageSize: number }
export interface AuthResult { access_token: string; token_type: string; expires_in: number; user: User }
export interface AdminRoute { name: string; path: string; component: string; title: string; permission: string; hidden?: boolean }
