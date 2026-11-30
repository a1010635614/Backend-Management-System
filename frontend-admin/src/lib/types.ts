export type Role = 'admin' | 'editor' | 'viewer'
export interface PublicAuthor { nickname: string; avatar_asset_id: string | null; bio: string | null }
export interface User { id: number; email: string; role: Role; permissions: string[]; nickname: string | null; avatar_asset_id: string | null; bio: string | null }
export interface ProfileInput { nickname?: string | null; avatar_asset_id?: string | null; bio?: string | null }
export interface Attachment { id: string; filename: string; contentType: string; size: number; url: string }
export interface Post { tags?:Tag[]; is_pinned?:boolean; id: number; title: string; summary: string; category: string; category_id?: number | null; cover_asset_id?: string | null; cover?: Attachment | null; reading_time_minutes?: number; status: 'draft' | 'published'; readMinutes: number; views: number; likes: number; likes_count?: number; createdAt: string; updatedAt: string; content?: string; attachments?: Attachment[]; author?: PublicAuthor }
export interface Category { id: number; name: string; slug: string; sort_order: number; count: number }
export interface Tag {id:number;name:string;slug:string;count?:number}
export interface FooterLink { name: string; url: string }
export interface SiteConfig { site_title: string | null; site_subtitle: string | null; announcement: string | null; icp_number: string | null; footer_links: FooterLink[]; about_markdown: string | null; updated_at?: string | null }
export interface Page<T> { items: T[]; total: number; page: number; pageSize: number }
export interface AuthResult { access_token: string; token_type: string; expires_in: number; user: User }
export interface AdminRoute { name: string; path: string; component: string; title: string; permission: string; hidden?: boolean }

export interface MediaAsset {id:string;filename:string;state:string;size:number;content_type:string;created_at:string;uploader:{id:number;nickname:string};reference_count:number;references:{post_content:number;post_cover:number;user_avatar:number;site_about:number};preview_path:string|null;delete_after:string;can_delete:boolean;delete_blocked_reason:string|null}
export interface AssetPage extends Page<MediaAsset> {cleanup_enabled:boolean}
export interface AnalyticsDay {day:string;pv:number;uv:number}
export interface AnalyticsTrends {days:7|30;timezone:'UTC';start_date:string;end_date:string;summary:{pv:number;uv:number};daily:AnalyticsDay[];top_posts:{id:number;title:string;pv:number}[];referrers:{source:string;pv:number}[]}
