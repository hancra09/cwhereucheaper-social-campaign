"""CWUC social video maker. Owner 14 Dec 2026: the 3D style only.

The old slideshow renderers (creative_v5, the lesson and episode frame drawers and the
live-site capture) were deleted on the owner's instruction: "please delete the ability for
buffer/github to make any future slide show videos". Every video is made by creative_3d.
Older item types are turned into a 5-beat 3D episode first; there is no other way to render.
"""
from pathlib import Path
from entertainment import VERSION as ENTERTAINMENT_VERSION
import json,re,hashlib,subprocess,os,shutil,datetime as dt
ROOT=Path(__file__).parent
ASSETS=ROOT/'creative-assets'
VOICE='af_heart'


def number_words(n):
 units=['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen']
 tens=['','','twenty','thirty','forty','fifty','sixty','seventy','eighty','ninety']
 n=int(n)
 if n<20:return units[n]
 if n<100:return tens[n//10]+('-'+units[n%10] if n%10 else '')
 if n<1000:return units[n//100]+' hundred'+(' and '+number_words(n%100) if n%100 else '')
 if n<1000000:return number_words(n//1000)+' thousand'+(' '+number_words(n%1000) if n%1000 else '')
 raise ValueError('Currency outside reviewed narration range')


def spoken(text):
 def currency(m):
  whole,_,cents=m[1].partition('.')
  result=number_words(whole)+' rand'
  if cents and int(cents):result+=' and '+number_words(cents.ljust(2,'0'))+' cents'
  return result
 text=re.sub(r'CWhereUCheaper\.co\.za','See Where You Cheaper dot co dot za',text,flags=re.I)
 text=re.sub(r'\bCWhereUCheaper\b','See Where You Cheaper',text,flags=re.I)
 text=re.sub(r'\bCWUC\b','See Where You Cheaper',text)
 return re.sub(r'\bR(\d+(?:\.\d{1,2})?)\b',currency,text)


def model_assets():
 root=Path(os.environ.get('CWUC_VOICE_ASSETS',str(Path.home()/'.cache/cwuc-voice-assets')));root.mkdir(parents=True,exist_ok=True)
 missing=[n for n in ('kokoro-v1.0.onnx','voices-v1.0.bin') if not(root/n).is_file()]
 if missing:
  cmd=['gh','release','download','model-files-v1.1','--repo','thewh1teagle/kokoro-onnx','--dir',str(root)]
  for n in missing:cmd+=['--pattern',n]
  subprocess.run(cmd,check=True,timeout=180)
 return root


def narrate(cfg,work):
 import numpy as np,soundfile as sf,onnxruntime as ort
 from kokoro_onnx import Kokoro
 assets=model_assets();options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
 session=ort.InferenceSession(str(assets/'kokoro-v1.0.onnx'),sess_options=options,providers=['CPUExecutionProvider'])
 engine=Kokoro.from_session(session,str(assets/'voices-v1.0.bin'))
 parts=[];cuts=[0.0];rate=24000
 for segment in cfg['segments']:
  audio,rate=engine.create(spoken(segment),voice=VOICE,lang='en-us',speed=.97,sentence_pause=.29,clause_pause=.12)
  lead = .03 if cfg.get('beats') else .12
  audio=np.concatenate([np.zeros(int(rate*lead),dtype=np.float32),audio,np.zeros(int(rate*.22),dtype=np.float32)])
  parts.append(audio);cuts.append(cuts[-1]+len(audio)/rate)
 minimum, maximum = (8, 28) if cfg.get('beats') else (18, 42)
 if not minimum <= cuts[-1] <= maximum:
  raise ValueError(f'Natural narration falls outside {minimum}–{maximum} seconds; manual script review required')
 audio=np.concatenate(parts);peak=float(np.max(np.abs(audio)))
 if not .01<peak<3:raise ValueError('Invalid narration signal')
 audio*=.88/peak;sf.write(work/'narration.wav',audio,rate,subtype='PCM_16')
 return {'voice':VOICE,'speed':.97,'cuts':cuts,'duration':cuts[-1],'script_segments':cfg['segments'],'spoken_segments':[spoken(x) for x in cfg['segments']],'audio_peak':.88}


def _as_episode(item,tag):
 """Any non-3D item (for example a viewer request) becomes a 3D episode, never a slideshow."""
 if item.get('creative_version')==ENTERTAINMENT_VERSION:return item
 from entertainment import episode_item
 m=re.fullmatch(r'(\d{8})-(early|am|pm)',str(tag))
 day,slot=(dt.datetime.strptime(m[1],'%Y%m%d').date(),m[2]) if m else (dt.date.today(),'am')
 ep=episode_item(item,day,slot);beats=list(ep['beats'])
 while len(beats)<5:beats.insert(len(beats)-2,('CHECK THE DETAILS','Match the exact product and size, then compare the final price.'))
 while len(beats)>5:beats[1:3]=[(beats[1][0],beats[1][1]+' '+beats[2][1])]
 return {**ep,'beats':tuple(beats),'script':' '.join(line for _,line in beats)}


def render_video(item,tag,destination,work):
 from PIL import Image
 import creative_3d
 work=Path(work);work.mkdir(parents=True,exist_ok=True)
 item=_as_episode(item,tag)
 cfg={**item,'segments':[line for _,line in item['beats']]}
 narration=narrate(cfg,work)
 extra=creative_3d.render(cfg,narration,work,destination)
 ff=shutil.which('ffmpeg')
 subprocess.run([ff,'-v','error','-i',str(destination),'-f','null','-'],check=True,timeout=90)
 sheet=Image.new('RGB',(810,960))
 for i,f in enumerate(sorted(work.glob('preview-*.jpg'))[:6]):sheet.paste(Image.open(f).resize((270,480)),((i%3)*270,(i//3)*480))
 sheet.save(work/'contact-sheet.jpg',quality=94)
 meta={**narration,'creative_version':ENTERTAINMENT_VERSION,'visual_mode':'3d','creative_renderer':extra['renderer'],
       'creative_policy':cfg.get('creative_policy'),'opening_asset':cfg.get('asset'),'storyboard':[h for h,_ in cfg['beats']],
       'width':1080,'height':1920,'fps':30,'bytes':Path(destination).stat().st_size,
       'sha256':hashlib.sha256(Path(destination).read_bytes()).hexdigest(),'ai_visual_disclosure':True,'warnings':[],**extra}
 (work/'creative-result.json').write_text(json.dumps(meta,indent=2)+'\n');return meta


if __name__=='__main__':
 import sys
 data=json.loads(Path(sys.argv[1]).read_text());print(json.dumps(render_video(data['content'],data['slot'],Path(sys.argv[2]),Path(sys.argv[3])),indent=2))
