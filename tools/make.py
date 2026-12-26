"""Usage: python3 make.py spec.json outdir
spec = list of {"name","kind":"reel"|"photo","css":{bg,fg,ac,cx},"shape":"circles"|"bars","align":"left"|"center","slides":[{"e":emoji,"h":headline (<b> = accent),"p":small text,"d":seconds,"cta":true}]}
Photos use only slides[0]. Reels are 1080x1920 with sound; photos 1080x1350. Prints a warning if text overflows."""
import asyncio,subprocess,sys,json,os,wave,zlib,numpy as np
from playwright.async_api import async_playwright
H=os.path.dirname(os.path.abspath(__file__));spec=json.load(open(sys.argv[1]));out=sys.argv[2];os.makedirs(out,exist_ok=True)
def snd(D,seed,p):
    r=np.random.default_rng(seed);sr=44100;n=int(sr*D);t=np.arange(n)/sr;a=np.zeros(n);root=r.choice([196,220,247,175]);bt=r.choice([.36,.42,.5]);sc=[1,1.25,1.5,2,1.667]
    for i in range(int(D/bt)):
        x=np.clip(t-i*bt,0,None);a+=np.where(t>=i*bt,.07*np.exp(-x*6)*np.sin(2*np.pi*root*2*sc[r.integers(5)]*x),0)
    a*=np.clip((D-t)/.8,0,1);w=wave.open(p,'wb');w.setparams((1,2,sr,n,'NONE',''));w.writeframes((np.clip(a,-1,1)*32000).astype('<i2').tobytes());w.close()
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    for k in spec:
      ph=k['kind']=='photo';k['photo']=ph
      if ph:k['slides']=k['slides'][:1]
      pg=await b.new_page(viewport={'width':540,'height':675 if ph else 960},device_scale_factor=2);await pg.goto('file://'+H+'/slides.html')
      await pg.evaluate('k=>setup(k)',k);await pg.evaluate('document.fonts.ready.then(()=>0)');o=await pg.evaluate('k=>setup(k)',k)
      if any(o):print('WARNING text overflow:',k['name'],o)
      f=os.path.join(out,k['name'])
      if ph:await pg.evaluate('seek(0)');await pg.screenshot(path=f+'.png')
      else:
        D=await pg.evaluate('T[T.length-1]');wav='/tmp/'+k['name']+'.wav';snd(D,zlib.crc32(k['name'].encode()),wav)
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-','-i',wav,'-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',f+'.mp4'],stdin=subprocess.PIPE)
        for i in range(int(D*30)):
          await pg.evaluate(f'seek({i/30})');ff.stdin.write(await pg.screenshot(type='jpeg',quality=92))
        ff.stdin.close();ff.wait()
      await pg.close();print('ok',k['name'])
    await b.close()
asyncio.run(main())
