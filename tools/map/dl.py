import requests,os,sys,re,time,numpy as np
from concurrent.futures import ThreadPoolExecutor
os.environ.update(AWS_NO_SIGN_REQUEST='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='4',GDAL_HTTP_RETRY_DELAY='1',GDAL_CACHEMAX='64')
import rasterio
s=requests.Session();s.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=40,max_retries=4))
def ter(a):
    x,y=a;f=f'ter/{x}_{y}.png'
    if os.path.exists(f):return 1
    r=s.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/6/{x}/{y}.png',timeout=60)
    if r.ok:open(f+'.t','wb').write(r.content);os.rename(f+'.t',f)
    return r.ok
B='https://esa-worldcover.s3.eu-central-1.amazonaws.com'
def keys():
    if os.path.exists('keys.txt'):return open('keys.txt').read().split()
    out=[];tok=None
    while 1:
        p={'list-type':2,'prefix':'v200/2021/map/'}
        if tok:p['continuation-token']=tok
        t=s.get(B+'/',params=p,timeout=60).text;out+=re.findall(r'<Key>([^<]+\.tif)</Key>',t);m=re.search(r'<NextContinuationToken>([^<]+)',t)
        if not m:break
        tok=m[1]
    open('keys.txt','w').write('\n'.join(out));return out
def cov(k):
    n=re.search(r'_([NS]\d+[EW]\d+)_',k)[1];f=f'cov/{n}.npy'
    if os.path.exists(f):return 1
    for i in range(3):
        try:
            with rasterio.open(f'{B}/{k}',overview_level=5) as r:a=r.read(1)
            np.save(f,a);return 1
        except Exception as e:err=e;time.sleep(1)
    print(k,str(err)[:100]);return 0
if __name__=='__main__':
    t=time.time()
    if sys.argv[1]=='ter':
        with ThreadPoolExecutor(32) as p:r=list(p.map(ter,[(x,y) for y in range(3,45) for x in range(64)]))
    else:
        K=keys()
        with ThreadPoolExecutor(32) as p:r=list(p.map(cov,K))
    print(sys.argv[1],sum(map(bool,r)),len(r),round(time.time()-t))
