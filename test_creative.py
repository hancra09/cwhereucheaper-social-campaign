import datetime as dt,json,re,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import campaign as c
import creative_engine as e
import media_delivery as m
from entertainment import VERSION as e_version
from cinematic import kinds as K

# A made-up shop stands in for the names that are never posted about.
K.NEVER_POSTED.add((10, K.fingerprint('hiddenshop')))

class CreativeSafety(unittest.TestCase):
 def test_story_bank_arithmetic_and_short_hooks(self):
  import stories
  self.assertNotEqual(len(stories.STORIES) % 3, 0)
  self.assertEqual(len({s['title'] for s in stories.STORIES}), len(stories.STORIES))
  money = lambda v: float(re.search(r'R([\d,]+(?:\.\d+)?)', v).group(1).replace(',', ''))
  for s in stories.STORIES:
   self.assertNotIn(':', s['title'])
   self.assertEqual(len(s['hooks']), 3, s['title'])
   for head, line in s['hooks']:
    self.assertLessEqual(len(line.split()), 11, line)
    self.assertLessEqual(len(head), 26, head)
   (a, b), win = s['compare']
   values = [money(a[1]), money(b[1])]
   self.assertEqual(values[win], min(values), s['title'])
   self.assertEqual(len(s['tags']), 2)
 def test_story_bank_covers_december_without_repeats(self):
  from entertainment import episode_item, fingerprint
  plan=json.loads((c.ROOT/'plans'/'2026-12.json').read_text())
  items=[episode_item(x,dt.date.fromisoformat(x['date']),x['slot']) for x in plan['items']]
  self.assertTrue(all(i['creative_policy']=='numbers-first-20261201' and i['is_example'] for i in items))
  self.assertEqual(len(items),len({fingerprint(i)[2] for i in items}))
  for i in items:
   caption=c.caption(i,'tiktok',i['date'].replace('-','')+'-'+i['slot'])
   self.assertIn('Illustrative prices', caption)
   self.assertIn('CWhereUCheaper', i['beats'][-2][1])
 def test_deal_alert_uses_only_same_product_national_recent_listings(self):
  import deals
  def block(name,shop,checked,price,note=''):
   return f'<h3>{name}</h3><p>at {shop} · checked {checked}</p><b>R{price}</b><a>Go to shop (opens {shop})</a><a>Track this price</a>{note}'
  html='<h1>Prices</h1><p>9 of 9 matching prices, cheapest good match first.</p>'+''.join([
   block('Jacobs Kronung Instant Coffee 200g','Pick n Pay','today, 06:49','279.99','<span>free delivery</span>'),
   block('Jacobs Kronung Instant Coffee 200gr','Takealot','30 Nov, 07:03','189.00','<span>+ R75 delivery</span>'),
   block('Jacobs Kronung Instant Coffee 200g','Clicks','today, 05:00','150.00','<span>delivery not confirmed</span>'),
   block('Jacobs Kronung Instant Coffee 200g','Superbhyper','today, 01:00','149.99','<span>Delivers in Durban &amp; KZN North Coast only</span>'),
   block('Jacobs Kronung Decaf Instant Coffee 200g','Makro','today, 01:00','99.99'),
   block('Nescafe Gold Instant Coffee 200g','Shop X','today, 01:00','150.00'),
   block('Nescafe Gold Instant Coffee 200g','Shop Y','12 Nov, 01:00','100.00')])
  now=dt.datetime(2026,12,1,15,tzinfo=deals.SAST)
  listings=deals.parse(html)
  self.assertEqual(len(listings),7)
  self.assertTrue(listings[3]['regional'])
  self.assertIsNone(listings[2]['total'])  # unconfirmed delivery: never in a saving (owner, 15 Dec 2026)
  deal=deals.find_deal(dt.date(2026,12,2),'am',fetcher=lambda q:html,now=now)
  self.assertEqual((deal['cheap']['shop'],deal['dear']['shop'],deal['gap']),('Takealot','Pick n Pay',15.99))
  story=deals.deal_story(deal)
  self.assertIn('R264 at Takealot (R189 + R75 delivery) vs R279.99 at Pick n Pay (R279.99 + free delivery), with each shop',story['caption'])
  self.assertIn('confirm at the shop',story['caption'])
  self.assertIn('1 Dec, 06:49',story['caption'])
  self.assertEqual(story['setup'][0],'JACOBS KRONUNG 200G')
  self.assertNotIn(':',story['title'])
  self.assertIsNone(deals.find_deal(dt.date(2026,12,2),'am',fetcher=lambda q:'<h3>x</h3>',now=now))
  self.assertIsNone(deals.find_deal(dt.date(2026,12,2),'am'))  # never live in unit tests
 def test_older_maker_skips_the_same_shop_as_the_daily_films(self):
  import deals
  card='<h1>Prices</h1><p>9 of 9 matching prices, cheapest good match first.</p><h3>%s</h3><p>at %s · checked today, 06:49</p><b>R20.00</b><span>free delivery</span>'
  self.assertEqual(len(deals.parse(card%('Rooibos Tea Bags 80s','Takealot'))),1)
  self.assertEqual(deals.parse(card%('Rooibos Tea Bags 80s','Hiddenshop')),[])
  quick={'groups':[{'name':'Rooibos Tea Bags 80s','offers':[{'shop':s,'price':20,'total':20,'seen':'2026-12-01 06:49'} for s in('Hiddenshop','Takealot')]}]}
  self.assertEqual([x['shop'] for x in deals.parse_quick(quick)],['Takealot'])
  row='<h1>Real specials this week</h1><table><tbody><tr><td>%s</td><td>Kettle 1.7L</td><td>R300</td><td>R200</td><td>33%%</td><td>03 Dec</td><td></td></tr></tbody></table>'
  self.assertEqual(len(deals.parse_real_deals(row%'Takealot')),1)
  self.assertEqual(deals.parse_real_deals(row%'Hiddenshop'),[])
 def test_real_special_reads_only_the_published_real_deals_table(self):
  import deals
  html=('<h1>Real specials this week</h1><table><thead><tr><th>Shop</th><th>Product</th></tr></thead><tbody>'
   '<tr><td>Hirsch\'s</td><td>Kenwood 45cm Fan - IF450</td><td>R1,499.99</td><td><strong>R999.99</strong></td>'
   '<td><strong>33%</strong><br><span>R500</span></td><td>03 Dec</td><td><a href="x">Check price</a></td></tr>'
   '<tr><td>Takealot</td><td>Tiny change item</td><td>R100</td><td><strong>R95</strong></td><td>5%</td><td>04 Dec</td><td></td></tr>'
   '</tbody></table>')
  rows=deals.parse_real_deals(html)
  self.assertEqual(len(rows),1)  # R5 saving is below the R10 floor
  self.assertEqual((rows[0]['shop'],rows[0]['usual'],rows[0]['now'],rows[0]['gap']),("Hirsch's",1499.99,999.99,500.0))
  now=dt.datetime(2026,12,5,9,tzinfo=deals.SAST)
  deals.USED.clear()
  drop=deals.find_price_drop(dt.date(2026,12,6),'am',fetcher=lambda:html,now=now)
  story=deals.drop_story(drop)
  self.assertIn("R999.99 at Hirsch's, usually R1499.99",story['caption'])
  self.assertIn('confirm at the shop',story['caption'])
  self.assertIn('checked 5 Dec',story['caption'])
  self.assertNotIn(':',story['title'])
  self.assertEqual(story['setup'],('KENWOOD 45CM FAN',"It usually sells for R1499.99 at Hirsch's."))
  self.assertTrue(story['hook'][1].startswith('Kenwood 45cm Fan'))
  self.assertEqual(deals.drop_label('Smeg 1.7L Retro Kettle Pink - KLF03PKEU-SA'),'SMEG 1.7L RETRO KETTLE')
  self.assertIsNone(deals.find_price_drop(dt.date(2026,12,6),'pm',fetcher=lambda:html,now=now))  # no repeats
  self.assertIsNone(deals.find_price_drop(dt.date(2026,12,6),'pm',fetcher=lambda:'<h1>Other</h1>',now=now))
  self.assertIsNone(deals.find_price_drop(dt.date(2026,12,6),'am'))  # never live in unit tests
 def test_every_old_content_item_becomes_a_five_beat_3d_episode(self):
  # Owner 14 Dec 2026: no slideshows. Old content types are turned into 3D episodes instead.
  items=json.loads((c.ROOT/'content.json').read_text())+json.loads((c.ROOT/'content-third.json').read_text())
  for i,item in enumerate(items):
   ep=e._as_episode({**item,'creative_version':'creative-v2','response_request_id':'a'*32},'20261216-am')
   self.assertEqual(len(ep['beats']),5,item['title'])
 def test_slideshow_renderers_are_gone(self):
  for name in ('creative_v5.py','site_capture.py'):
   self.assertFalse((c.ROOT/name).exists(),name)
  for name in ('lesson','render','render_episode','story_cutaway','giveaway_end_card'):
   self.assertFalse(hasattr(e,name),name)
 def test_retention_first_campaign_has_distinct_art_and_auditable_captions(self):
  day = dt.date(2026, 11, 21)
  items = [c.scheduled_item(day, slot) for slot in c.SLOTS]
  self.assertEqual(len({item['format'] for item in items}), 3)
  self.assertEqual(len({item['asset'] for item in items}), 3)
  for item in items:
   self.assertEqual(item['creative_version'], e_version)
   self.assertTrue((e.ASSETS / item['asset']).is_file())
   self.assertEqual(item['beats'][-1][0], 'FREE ACCOUNT · LINK IN BIO')
   self.assertIn('CWhereUCheaper.co.za', item['beats'][-1][1])
   tag = f"20261121-{item['slot']}"
   caption = c.caption(item, 'tiktok', tag)
   self.assertIn('utm_content=' + tag + '\n', caption)
   self.assertNotIn('Start your next price check', caption)
   self.assertEqual(c.campaign_posts([{'text': caption}]), [{'text': caption}])
   # TikTok search captions have no link, only "(ref <slot>)"; the audit must still see them.
   search_caption = 'Cheapest Omo 3kg in South Africa ... #Omo #Makro #SouthAfrica #Specials (ref 20261210-am)'
   self.assertEqual(c.campaign_posts([{'text': search_caption}]), [{'text': search_caption}])
   self.assertEqual(c.campaign_posts([{'text': 'Someone else mentions ref 2026 and nothing more'}]), [])
  tomorrow = c.scheduled_item(day + dt.timedelta(days=1), 'early')
  self.assertEqual(tomorrow['creative_version'], e_version)
  self.assertNotEqual(items[0]['script'], tomorrow['script'])

 def test_rand_pronunciation_preserves_currency_amount(self):
  self.assertEqual(e.spoken('R30 for 500 grams and R9.99 delivery.'),'thirty rand for 500 grams and nine rand and ninety-nine cents delivery.')
 def test_versioned_delivery_does_not_reuse_old_cached_bytes(self):
  tree=[{'path':'20261112-am.mp4','mode':'100644','type':'blob','sha':'old'},{'path':'20261112-am-creative-v2.mp4','mode':'100644','type':'blob','sha':'new'}]
  gh=Mock(side_effect=[{'object':{'sha':'c'}},{'tree':{'sha':'t'}},{'tree':tree}])
  url=m.publish('20261112-am',f'https://github.com/{c.REPO}/releases/download/20261112-am/video-creative-v2.mp4',gh=gh,request=Mock(return_value=b'0000ftyprest'),repo=c.REPO,now=dt.datetime(2026,11,12))
  self.assertTrue(url.endswith('/20261112-am-creative-v2.mp4'))
  self.assertEqual(gh.call_count,3)
 def test_v4_cache_accepts_only_exact_same_slot_archive(self):
  entries=[{'path':'20261122-am-creative-v5.mp4','type':'blob','mode':'100644','sha':'v4'}]
  fake=lambda: Mock(side_effect=[{'object':{'sha':'c'}},{'tree':{'sha':'t'}},{'tree':entries}])
  raw=Mock(return_value=b'0000ftypv4')
  url=f'https://github.com/{c.REPO}/releases/download/20261122-am/video-creative-v5.mp4'
  now=dt.datetime(2026,11,22)
  self.assertTrue(m.publish('20261122-am',url,gh=fake(),request=raw,repo=c.REPO,now=now).endswith('/20261122-am-creative-v5.mp4'))
  with self.assertRaises(ValueError):
   m.publish('20261122-am',url.replace('20261122-am','20261123-am'),gh=fake(),request=raw,repo=c.REPO,now=now)
 def test_cache_drops_published_slots_and_stale_versions(self):
  now=dt.datetime(2026,12,1,15,tzinfo=dt.timezone.utc)
  entries=[{'path':p,'type':'blob','mode':'100644','sha':p} for p in
   ['20261128-am-creative-v5.mp4','20261130-am-creative-v5.mp4','20261202-pm-creative-v5.mp4',
    '20261202-pm-creative-v6.mp4','20261202-pm-creative-v7.mp4','20261202-early-creative-v7.mp4']]
  self.assertNotIn('20261128-am-creative-v5.mp4',[e['path'] for e in m.retained(entries,now)])
  posted={}
  def gh(path,data=None,method='GET'):
   if path=='git/ref/heads/public-video-cache': return {'object':{'sha':'c'}}
   if path=='git/commits/c': return {'tree':{'sha':'t'}}
   if path=='git/trees/t': return {'tree':entries}
   if path=='git/blobs': return {'sha':'new'}
   if path=='git/trees': posted['tree']=[e['path'] for e in data['tree']]; return {'sha':'nt'}
   if path=='git/commits': return {'sha':'nc'}
   return {}
  url=f'https://github.com/{c.REPO}/releases/download/20261202-pm/video-creative-v8.mp4'
  with patch('subprocess.check_output',return_value=b'0000ftypmp42'):
   m.publish('20261202-pm',url,gh=gh,request=lambda u:b'0000ftyp',repo=c.REPO,now=now)
  self.assertEqual(sorted(posted['tree']),['20261130-am-creative-v5.mp4','20261202-early-creative-v7.mp4',
   '20261202-pm-creative-v7.mp4','20261202-pm-creative-v8.mp4'])
 def test_v6_v4_cache_accepts_only_exact_same_slot_archive(self):
  entries=[{'path':'20261122-am-creative-v6.mp4','type':'blob','mode':'100644','sha':'v4'}]
  fake=lambda: Mock(side_effect=[{'object':{'sha':'c'}},{'tree':{'sha':'t'}},{'tree':entries}])
  raw=Mock(return_value=b'0000ftypv4')
  url=f'https://github.com/{c.REPO}/releases/download/20261122-am/video-creative-v6.mp4'
  now=dt.datetime(2026,11,22)
  self.assertTrue(m.publish('20261122-am',url,gh=fake(),request=raw,repo=c.REPO,now=now).endswith('/20261122-am-creative-v6.mp4'))
  with self.assertRaises(ValueError):
   m.publish('20261122-am',url.replace('20261122-am','20261123-am'),gh=fake(),request=raw,repo=c.REPO,now=now)
 def upgrade_fixture(self,status='scheduled'):
  item=c.campaign_item(dt.date(2026,11,12),'early');tag='20261112-early';url='https://public/new.mp4'
  posts=[{'id':s,'channelId':v,'status':status,'text':c.caption(item,s,tag),'dueAt':'2026-11-12T06:00:00Z','assets':[{'source':'old'}]} for s,v in c.CHANNELS.items()]
  ledger={'slot':tag,'content':item,'video':'old-video','posts':dict(zip(c.CHANNELS,posts))};release={'body':json.dumps(ledger),'id':1}
  channels=[{'service':s,'id':v,'serviceId':c.FACEBOOK_PAGE_ID if s=='facebook' else 'existing'} for s,v in c.CHANNELS.items()]
  def api(query,variables):
   if query.startswith('query'):return {'channels':channels}
   p=variables['input'];before=next(x for x in posts if x['id']==p['id'])
   self.assertNotIn('mode',p);self.assertNotIn('dueAt',p)
   return {'editPost':{'post':{**before,'text':p['text'],'assets':[{'source':url}]}}}
  return tag,url,posts,release,api
 def test_upgrade_preserves_three_ids_times_and_never_creates_a_post(self):
  tag,url,posts,release,api=self.upgrade_fixture()
  with patch.object(c,'buffer',side_effect=api) as mutation,patch.object(c,'existing_posts',return_value=posts),patch.object(c,'read_release',side_effect=lambda t:release if t==tag else None),patch.object(c,'creative_asset',return_value=('new',{'voice':'af_heart'})),patch.object(c,'delivery_url',return_value=url),patch.object(c,'save'):
   c.upgrade_creative(dt.datetime(2026,11,12,6,tzinfo=c.SAST))
  self.assertEqual(mutation.call_count,1+len(c.CHANNELS))
  self.assertTrue(all('createPost' not in x.args[0] for x in mutation.call_args_list))
 def test_upgrade_refuses_already_published_posts(self):
  tag,url,posts,release,api=self.upgrade_fixture('sent')
  with patch.object(c,'buffer',side_effect=api) as mutation,patch.object(c,'existing_posts',return_value=posts),patch.object(c,'read_release',side_effect=lambda t:release if t==tag else None),patch.object(c,'creative_asset') as render:
   c.upgrade_creative(dt.datetime(2026,11,12,6,tzinfo=c.SAST))
   render.assert_not_called();self.assertEqual(mutation.call_count,1)

 def test_three_queue_repairs_have_distinct_product_art_and_facts(self):
  sunday, monday = dt.date(2026,11,22), dt.date(2026,11,23)
  items = [c.scheduled_item(sunday,'am'), c.scheduled_item(monday,'early'), c.scheduled_item(monday,'am')]
  self.assertEqual([item['asset'] for item in items], ['pouches.png','bottles.png','receipt.jpg'])
  self.assertEqual(len({line for item in items for _, line in item['beats'][:-1]}),12)
  self.assertTrue(all(item['beats'][-1][1].endswith('Link in bio.') for item in items))
  self.assertIn('R54 divided by six is R9 each.',items[2]['script'])
  self.assertIn('R8 in this example',items[2]['script'])
  self.assertNotIn('I came for do the division',items[2]['script'])

 def test_previous_mini_story_caption_stays_reconcilable(self):
  item = {'title':'Old title','caption':'Old caption. What would you check first?',
          'creative_version':'creative-v3','format':'pov'}
  text = c.caption(item, 'tiktok', '20261122-am')
  self.assertIn('utm_campaign=retention_first_story',text)
  self.assertIn('Old caption. What would you check first?',text)

 def test_upgrade_does_not_edit_when_post_started_while_rendering(self):
  tag,url,posts,release,api=self.upgrade_fixture()
  changed=[dict(x,status='sending') for x in posts]
  with patch.object(c,'buffer',side_effect=api) as mutation,patch.object(c,'existing_posts',side_effect=[posts,changed]),patch.object(c,'read_release',side_effect=lambda t:release if t==tag else None),patch.object(c,'creative_asset',return_value=('new',{'voice':'af_heart'})),patch.object(c,'delivery_url',return_value=url),patch.object(c,'save') as persist:
   c.upgrade_creative(dt.datetime(2026,11,12,6,tzinfo=c.SAST),only_slots={tag})
  self.assertEqual(mutation.call_count,1)
  self.assertNotIn('creative_version',persist.call_args.args[1]['content'])

 def test_upgrade_filters_requested_slots(self):
  tag,url,posts,release,api=self.upgrade_fixture()
  with patch.object(c,'buffer',side_effect=api) as mutation,patch.object(c,'existing_posts',return_value=posts),patch.object(c,'read_release') as lookup:
   c.upgrade_creative(dt.datetime(2026,11,12,6,tzinfo=c.SAST),only_slots=set())
  lookup.assert_not_called();self.assertEqual(mutation.call_count,1)

 def test_month_plans_produce_unique_spoken_bodies(self):
  from content_factory import build_month
  from entertainment import episode_item,fingerprint
  for month in ('2026-12','2027-01','2027-02'):
   plan=build_month(month)
   stories=[episode_item(item,dt.date.fromisoformat(item['date']),item['slot']) for item in plan['items']]
   self.assertEqual(len(stories),len({fingerprint(item)[2] for item in stories}))
   self.assertTrue(all(2<=len(item['beats'])<=5 for item in stories))

 def test_freshness_blocks_repeated_idea_even_when_words_change(self):
  day=dt.date(2026,11,24)
  target=c.scheduled_item(day,'am')
  old=c.scheduled_item(dt.date(2026,11,23),'early')
  self.assertNotEqual(target['script'],old['script'])
  release={'body':json.dumps({'content':old,'posts':{'youtube':{'status':'scheduled'}}})}
  with patch.object(c,'read_release',side_effect=lambda tag: release if tag=='20261123-early' else None):
   self.assertIsNone(c.fresh_story(target,day,'am'))

 def test_freshness_uses_other_approved_shot_when_previous_slot_missing(self):
  day=dt.date(2026,11,25)
  target=c.scheduled_item(day,'early')
  old=c.scheduled_item(dt.date(2026,11,24),'am')
  old['asset']=target['asset']
  release={'body':json.dumps({'content':old,'posts':{'youtube':{'status':'scheduled'}}})}
  with patch.object(c,'read_release',side_effect=lambda tag: release if tag=='20261124-am' else None):
   result=c.fresh_story(target,day,'early')
  self.assertIsNotNone(result)
  self.assertNotEqual(result['asset'],old['asset'])
  self.assertEqual(result['script'],target['script'])
  self.assertIn((result['format'],result['asset']),target['visual_options'])

 def test_viewer_script_keeps_actual_sourced_claims_with_new_ending(self):
  from entertainment import episode_item,CTA
  day=dt.date(2026,11,26)
  item={'title':'R9.99: Example Juice','script':'A retailer listed Example Juice at R9.99. Delivery is extra.',
        'caption':'Observed listing: https://example.com/a',
        'evidence_product_id':'12','evidence_product':'Example Juice','evidence_price':'9.99',
        'evidence_url':'https://example.com/a','response_request_id':'a'*32}
  story=episode_item(item,day,'early')
  self.assertIn(item['script'],story['script'])
  self.assertEqual(story['caption'],item['caption'])
  self.assertEqual(story['evidence_url'],item['evidence_url'])
  self.assertEqual(story['beats'][-1],CTA)
  self.assertTrue(story['is_price_evidence'])
  self.assertNotIn('Illustrative prices.',c.caption(story,'youtube','20261126-early'))

 def test_legacy_archive_cannot_create_fresh_post(self):
  import datetime
  release={'id':1,'body':json.dumps({'video':'https://example.com/video.mp4'}),'assets':[]}
  channels=[{'service':s,'id':v,'serviceId':c.FACEBOOK_PAGE_ID if s=='facebook' else 'existing'} for s,v in c.CHANNELS.items()]
  with patch.object(c,'buffer',return_value={'channels':channels}) as api,patch.object(c,'existing_posts',return_value=[]),patch.object(c,'load_release',return_value=release):
   with self.assertRaisesRegex(RuntimeError,'Legacy or unverified'):
    c.run(datetime.date(2026,11,25),'am',now=datetime.datetime(2026,11,25,6,tzinfo=c.SAST))
  self.assertEqual(api.call_count,1)

if __name__=='__main__':unittest.main()
