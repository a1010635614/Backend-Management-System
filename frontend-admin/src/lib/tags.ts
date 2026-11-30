// The API performs full Unicode casefold. These common equivalents provide
// immediate feedback; the saved server response is the canonical authority.
export function normalizeTags(values:unknown):string[]{
  if(!Array.isArray(values)||values.length>64)throw new Error('最多8个不同标签')
  const names=values.map(value=>{
    if(typeof value!=='string'||value.length>512)throw new Error('标签须为1～24个字符')
    const normalized=value.normalize('NFKC')
    if(/\p{C}/u.test(normalized))throw new Error('标签不能包含控制字符')
    const name=normalized.trim().replace(/\s+/gu,' ').toLowerCase().replace(/ß/g,'ss').replace(/ς/g,'σ')
    if(!name||Array.from(name).length>24)throw new Error('标签须为1～24个字符')
    return name
  })
  const unique=[...new Set(names)].sort()
  if(unique.length>8)throw new Error('最多8个不同标签')
  return unique
}
