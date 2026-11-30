"""Purpose-separated identities and owner-bound Redis reservations."""
from hashlib import sha256
import hmac
import ipaddress
import secrets

from fastapi import HTTPException
from redis.exceptions import RedisError
from app.core.config import get_settings

COOKIE = 'blog-interaction-visitor'
RESERVE = '''
local state=redis.call('HGET',KEYS[3],'state')
if state then return {state=='done' and 2 or 3,redis.call('TTL',KEYS[3])} end
if #KEYS==5 and redis.call('EXISTS',KEYS[5])==1 then return {0,redis.call('TTL',KEYS[5])} end
for i=1,2 do
 local n=redis.call('INCR',KEYS[i])
 if n==1 then redis.call('EXPIRE',KEYS[i],60) end
 if n>tonumber(ARGV[1]) then return {0,redis.call('TTL',KEYS[i])} end
end
if tonumber(ARGV[4])>0 then
 if not redis.call('SET',KEYS[4],ARGV[3],'NX','EX',ARGV[4]) then return {0,redis.call('TTL',KEYS[4])} end
end
redis.call('HSET',KEYS[3],'owner',ARGV[3],'state','pending')
redis.call('EXPIRE',KEYS[3],ARGV[2])
if #KEYS==5 then redis.call('HSET',KEYS[5],'owner',ARGV[3],'state','pending');redis.call('EXPIRE',KEYS[5],ARGV[2]) end
return {1,ARGV[2]}
'''
FINISH = '''
for i=1,#KEYS do
 if redis.call('HGET',KEYS[i],'owner')~=ARGV[1] then return 0 end
end
for i=1,#KEYS do
 if ARGV[2]=='done' then redis.call('HSET',KEYS[i],'state','done') else redis.call('DEL',KEYS[i]) end
end
return 1
'''


def digest(purpose, value):
    return hmac.new(get_settings().jwt_secret.encode(), (purpose+'\0'+value).encode(), sha256).hexdigest()


def identities(request, response, user):
    raw = request.client.host if request.client else 'unknown'
    try: raw = str(ipaddress.ip_address(raw))
    except ValueError: raw = 'unknown'
    ip = digest('interaction-ip-v1', raw)
    cookie = request.cookies.get(COOKIE, '')
    parts = cookie.split('.')
    valid = (len(parts)==2 and len(parts[0])==48 and len(parts[1])==64
             and all(c in '0123456789abcdef' for c in parts[0]+parts[1])
             and hmac.compare_digest(parts[1], digest('visitor-cookie-v1',parts[0])))
    visitor = parts[0] if valid else secrets.token_hex(24)
    if not valid:
        response.set_cookie(COOKIE, visitor+'.'+digest('visitor-cookie-v1',visitor), max_age=30*86400,
            httponly=True, secure=get_settings().app_env=='production', samesite='lax', path='/api')
    voter = digest('interaction-voter-v1', 'user:'+str(user.id) if user else 'visitor:'+visitor)
    return ip, voter


async def reserve(cache, kind, post_id, ip, voter, content='', guest=False):
    key = 'blog:interaction:'+digest(kind+'-duplicate-v1',str(post_id)+':'+voter+':'+content)
    owner = secrets.token_hex(24)
    keys = ['blog:interaction:'+digest(kind+'-ip-budget',ip),
            'blog:interaction:'+digest(kind+'-voter-budget',voter), key,
            'blog:interaction:'+digest(kind+'-cold-ip',str(post_id)+':'+ip)]
    if kind=='comment': keys.append('blog:interaction:'+digest('comment-ip-duplicate',str(post_id)+':'+ip+':'+content))
    try:
        state, ttl = await cache.eval(RESERVE,len(keys),*keys,3 if kind=='comment' else 30,
                                      60 if kind=='comment' else 86400,owner,60 if guest and kind=='like' else 0)
    except RedisError:
        raise HTTPException(503,'互动服务暂不可用') from None
    if state==0 or (kind=='comment' and state in (2,3)):
        raise HTTPException(429,'提交过于频繁或内容重复，请稍后再试',headers={'Retry-After':str(max(1,int(ttl)))})
    if state==3:
        raise HTTPException(503,'上次点赞结果尚在确认，请稍后刷新',headers={'Retry-After':'30'})
    return [key,keys[4]] if kind=='comment' else [key], owner, state==2


async def finish(cache, key, owner, committed):
    try:
        result=await cache.eval(FINISH,len(key),*key,owner,'done' if committed else 'delete')
        if committed and result!=1: raise RedisError('Reservation lost')
    except RedisError:
        if committed: raise HTTPException(503,'操作已处理但确认暂不可用，请刷新查看') from None
