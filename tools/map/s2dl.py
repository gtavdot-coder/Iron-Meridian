# Sentinel-2 true colour, one small picture per degree square (ESA WorldCover yearly composite)
import requests,re,os,time,sys,numpy as np
from concurrent.futures import ThreadPoolExecutor
os.environ.update(AWS_NO_SIGN_REQUEST='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='4',GDAL_HTTP_RETRY_DELAY='1',GDAL_CACHEMAX='64',GDAL_NUM_THREADS='1',GDAL_INGESTED_BYTES_AT_OPEN='32768')
import rasterio
B='https://esa-worldcover-s2.s3.eu-central-1.amazonaws.com'
def keys():
    if os.path.exists('s2keys.txt'):return open('s2keys.txt').read().split()
    s=requests.Session();out=[];tok=None
    while 1:
        p={'list-type':2,'prefix':'rgbnir/2021/'}
        if tok:p['continuation-token']=tok
        t=s.get(B+'/',params=p,timeout=60).text;out+=re.findall(r'<Key>([^<]+\.tif)</Key>',t);m=re.search(r'<NextContinuationToken>([^<]+)',t)
        if not m:break
        tok=m[1]
    open('s2keys.txt','w').write('\n'.join(out));return out
def job(k):
    n=re.search(r'_([NS]\d+[EW]\d+)_',k)[1];f=f's2/{n}.npy'
    if os.path.exists(f):return 1
    for i in range(3):
        try:
            with rasterio.open(f'{B}/{k}',overview_level=3) as r:a=r.read([1,2,3])
            a=a[:,:a.shape[1]//6*6,:a.shape[2]//6*6].astype(np.float32);c,h,w=a.shape
            q=a.reshape(c,h//6,6,w//6,6);v=(q>0).all(0).astype(np.float32);s=v.sum((1,3));o=(q*v).sum((2,4))/np.maximum(s,1)
            np.save(f,np.concatenate([o,s[None]*100]).astype(np.uint16));return 1
        except Exception as e:err=e;time.sleep(1)
    print(k,str(err)[:100]);return 0
if __name__=='__main__':
    K=keys();t=time.time()
    if len(sys.argv)<2:print(len(K));sys.exit()
    n=int(sys.argv[1]);K=K[n::4]
    with ThreadPoolExecutor(20) as p:r=list(p.map(job,K))
    print(n,sum(r),len(r),round(time.time()-t))
