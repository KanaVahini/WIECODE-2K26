import json, pathlib, re, collections
ROOT=pathlib.Path(__file__).resolve().parents[1]; S=ROOT/'backend/data/seed'; E=ROOT/'ml/eval'
def dump(p,x):
 p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
# Each row: slot, English question/reply, Kannada question/reply, Hindi question/reply.
DATA={
'hospital_opd':('doctor','''complaint|What brings you here?|My concern is {complaint}.|ಏನು ತೊಂದರೆ?|ನನ್ನ ಸಮಸ್ಯೆ {complaint}.|क्या परेशानी है?|मेरी समस्या {complaint} है।
duration|How long have you been unwell?|It has been {duration}.|ಎಷ್ಟು ದಿನದಿಂದ ತೊಂದರೆ ಇದೆ?|{duration} ಆಗಿದೆ.|कब से परेशानी है?|{duration} से है।
allergy|Do you have drug allergies?|I am allergic to {allergy}.|ಔಷಧದ ಅಲರ್ಜಿ ಇದೆಯೇ?|ನನಗೆ {allergy} ಅಲರ್ಜಿ ಇದೆ.|किस दवा से एलर्जी है?|मुझे {allergy} से एलर्जी है।
condition|Do you have a chronic illness?|I have {condition}.|ದೀರ್ಘಕಾಲದ ಕಾಯಿಲೆ ಇದೆಯೇ?|ನನಗೆ {condition} ಇದೆ.|कोई पुरानी बीमारी है?|मुझे {condition} है।
medication|What medicine do you take?|I take {medication}.|ಯಾವ ಔಷಧ ತೆಗೆದುಕೊಳ್ಳುತ್ತೀರಿ?|ನಾನು {medication} ತೆಗೆದುಕೊಳ್ಳುತ್ತೇನೆ.|कौन सी दवा लेते हैं?|मैं {medication} लेता/लेती हूँ।
blood_group|What is your blood group?|My blood group is {blood_group}.|ನಿಮ್ಮ ರಕ್ತದ ಗುಂಪು ಯಾವುದು?|ನನ್ನ ರಕ್ತದ ಗುಂಪು {blood_group}.|आपका ब्लड ग्रुप क्या है?|मेरा ब्लड ग्रुप {blood_group} है।
name|What is your name?|My name is {name}.|ನಿಮ್ಮ ಹೆಸರು ಏನು?|ನನ್ನ ಹೆಸರು {name}.|आपका नाम क्या है?|मेरा नाम {name} है।
records|Can I see your reports?|Let me check my reports.|ವರದಿಗಳನ್ನು ತೋರಿಸುತ್ತೀರಾ?|ನನ್ನ ವರದಿಗಳನ್ನು ನೋಡುತ್ತೇನೆ.|रिपोर्ट दिखाएँगे?|मैं अपनी रिपोर्ट देख लूँ।
communication|Can you speak?|I communicate using this device.|ನೀವು ಮಾತನಾಡಬಹುದೇ?|ನಾನು ಈ ಸಾಧನದ ಮೂಲಕ ಸಂವಹನ ಮಾಡುತ್ತೇನೆ.|क्या आप बोल सकते हैं?|मैं इस उपकरण से संवाद करता/करती हूँ।
clarify|Did you understand the instructions?|Please explain again.|ಸೂಚನೆ ಅರ್ಥವಾಯಿತೇ?|ದಯವಿಟ್ಟು ಮತ್ತೆ ವಿವರಿಸಿ.|निर्देश समझ आए?|कृपया फिर समझाएँ।'''),
'pharmacy':('pharmacist','''purpose|What do you need?|I need {purpose}.|ಏನು ಬೇಕು?|ನನಗೆ {purpose} ಬೇಕು.|क्या चाहिए?|मुझे {purpose} चाहिए।
allergy|Any medicine allergies?|I am allergic to {allergy}.|ಔಷಧಕ್ಕೆ ಅಲರ್ಜಿ ಇದೆಯೇ?|ನನಗೆ {allergy} ಅಲರ್ಜಿ ಇದೆ.|दवा से एलर्जी है?|मुझे {allergy} से एलर्जी है।
medication|Which medicine do you use?|I take {medication}.|ಯಾವ ಔಷಧ ಬಳಸುತ್ತೀರಿ?|ನಾನು {medication} ತೆಗೆದುಕೊಳ್ಳುತ್ತೇನೆ.|कौन सी दवा लेते हैं?|मैं {medication} लेता/लेती हूँ।
prescription|Do you have a prescription?|Let me check my prescription.|ಚೀಟಿ ಇದೆಯೇ?|ನನ್ನ ಚೀಟಿ ನೋಡುತ್ತೇನೆ.|पर्ची है?|मैं अपनी पर्ची देख लूँ।
price|Is this price okay?|Please tell me the total price.|ಈ ಬೆಲೆ ಸರಿಯೇ?|ಒಟ್ಟು ಬೆಲೆ ತಿಳಿಸಿ.|यह कीमत ठीक है?|कुल कीमत बताइए।
dosage|Do you know how to take it?|Please explain the prescribed instructions.|ಹೇಗೆ ತೆಗೆದುಕೊಳ್ಳಬೇಕು ಗೊತ್ತೇ?|ವೈದ್ಯರ ಸೂಚನೆ ವಿವರಿಸಿ.|लेने का तरीका पता है?|कृपया डॉक्टर के निर्देश समझाएँ।
expiry|Anything else to check?|Please show the expiry date.|ಇನ್ನೇನಾದರೂ ನೋಡಬೇಕೇ?|ಅವಧಿ ಮುಗಿಯುವ ದಿನಾಂಕ ತೋರಿಸಿ.|और कुछ देखना है?|समाप्ति तिथि दिखाइए।
receipt|Do you need a bill?|Please give me a bill.|ಬಿಲ್ ಬೇಕೇ?|ದಯವಿಟ್ಟು ಬಿಲ್ ಕೊಡಿ.|बिल चाहिए?|कृपया बिल दीजिए।
alternative|Can I offer a substitute?|Please check with my doctor first.|ಬೇರೆ ಔಷಧ ಕೊಡಬಹುದೇ?|ಮೊದಲು ವೈದ್ಯರನ್ನು ಕೇಳಿ.|दूसरी दवा दे दूँ?|पहले मेरे डॉक्टर से पूछिए।
clarify|Is everything clear?|Please explain again.|ಎಲ್ಲವೂ ಅರ್ಥವಾಯಿತೇ?|ಮತ್ತೆ ವಿವರಿಸಿ.|सब समझ आया?|फिर समझाइए।'''),
'bank':('bank_staff','''purpose|What service do you need?|I need {purpose}.|ಯಾವ ಸೇವೆ ಬೇಕು?|ನನಗೆ {purpose} ಬೇಕು.|कौन सी सेवा चाहिए?|मुझे {purpose} चाहिए।
name|What is your name?|My name is {name}.|ನಿಮ್ಮ ಹೆಸರು ಏನು?|ನನ್ನ ಹೆಸರು {name}.|नाम क्या है?|मेरा नाम {name} है।
account_type|Which account type?|I have a {account_type} account.|ಯಾವ ರೀತಿಯ ಖಾತೆ?|ನನ್ನದು {account_type} ಖಾತೆ.|किस प्रकार का खाता है?|मेरा {account_type} खाता है।
account_last4|What are the last four digits?|The last four digits are {account_last4}.|ಕೊನೆಯ ನಾಲ್ಕು ಅಂಕೆಗಳು ಯಾವುವು?|ಕೊನೆಯ ನಾಲ್ಕು ಅಂಕೆಗಳು {account_last4}.|अंतिम चार अंक क्या हैं?|अंतिम चार अंक {account_last4} हैं।
bank|Which bank is your account with?|My account is with {bank}.|ಯಾವ ಬ್ಯಾಂಕಿನಲ್ಲಿ ಖಾತೆ ಇದೆ?|ನನ್ನ ಖಾತೆ {bank} ನಲ್ಲಿ ಇದೆ.|किस बैंक में खाता है?|मेरा खाता {bank} में है।
kyc|Have you brought your documents?|Let me check my documents.|ದಾಖಲೆ ತಂದಿದ್ದೀರಾ?|ನನ್ನ ದಾಖಲೆಗಳನ್ನು ನೋಡುತ್ತೇನೆ.|दस्तावेज लाए हैं?|मैं अपने दस्तावेज देख लूँ।
form|Can you fill this form?|Please explain the form.|ಅರ್ಜಿ ತುಂಬುತ್ತೀರಾ?|ಅರ್ಜಿಯನ್ನು ವಿವರಿಸಿ.|फॉर्म भरेंगे?|फॉर्म समझाइए।
secret|What is your PIN?|I do not share my PIN or OTP.|ನಿಮ್ಮ ಪಿನ್ ಏನು?|ನಾನು ಪಿನ್ ಅಥವಾ ಒಟಿಪಿ ಹಂಚುವುದಿಲ್ಲ.|आपका पिन क्या है?|मैं पिन या ओटीपी साझा नहीं करता/करती।
receipt|Would you like a receipt?|Please give me a receipt.|ರಸೀದಿ ಬೇಕೇ?|ರಸೀದಿ ಕೊಡಿ.|रसीद चाहिए?|रसीद दीजिए।
clarify|Do you understand the process?|Please explain the process again.|ವಿಧಾನ ಅರ್ಥವಾಯಿತೇ?|ವಿಧಾನ ಮತ್ತೆ ವಿವರಿಸಿ.|प्रक्रिया समझ आई?|प्रक्रिया फिर समझाइए।'''),
'police':('police_officer','''purpose|Why have you come here?|I need {purpose}.|ಏಕೆ ಬಂದಿದ್ದೀರಿ?|ನನಗೆ {purpose} ಬೇಕು.|क्यों आए हैं?|मुझे {purpose} चाहिए।
name|What is your name?|My name is {name}.|ನಿಮ್ಮ ಹೆಸರು ಏನು?|ನನ್ನ ಹೆಸರು {name}.|नाम क्या है?|मेरा नाम {name} है।
city|Where do you live?|I live in {city}.|ಎಲ್ಲಿ ವಾಸಿಸುತ್ತೀರಿ?|ನಾನು {city} ನಲ್ಲಿ ವಾಸಿಸುತ್ತೇನೆ.|कहाँ रहते हैं?|मैं {city} में रहता/रहती हूँ।
incident|What happened?|{incident}.|ಏನಾಯಿತು?|{incident}.|क्या हुआ?|{incident}।
location|Where did it happen?|It happened at {location}.|ಎಲ್ಲಿ ನಡೆಯಿತು?|{location} ನಲ್ಲಿ ನಡೆಯಿತು.|कहाँ हुआ?|{location} में हुआ।
contact|Who should we contact?|Please contact my {contact}.|ಯಾರನ್ನು ಸಂಪರ್ಕಿಸಬೇಕು?|ನನ್ನ {contact} ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ.|किससे संपर्क करें?|मेरे {contact} से संपर्क करें।
proof|Do you have evidence?|Let me check what I have.|ಸಾಕ್ಷಿ ಇದೆಯೇ?|ನನ್ನ ಬಳಿ ಏನಿದೆ ನೋಡುತ್ತೇನೆ.|कोई सबूत है?|मैं देख लूँ कि मेरे पास क्या है।
copy|Do you need a complaint copy?|Please give me a copy.|ದೂರಿನ ಪ್ರತಿ ಬೇಕೇ?|ಪ್ರತಿ ಕೊಡಿ.|शिकायत की प्रति चाहिए?|कृपया प्रति दीजिए।
communication|Can you tell me verbally?|Please let me use my device.|ಮಾತಿನಲ್ಲಿ ಹೇಳುತ್ತೀರಾ?|ನನ್ನ ಸಾಧನ ಬಳಸಲು ಬಿಡಿ.|बोलकर बता सकते हैं?|मुझे उपकरण इस्तेमाल करने दीजिए।
clarify|Did you understand?|Please repeat slowly.|ಅರ್ಥವಾಯಿತೇ?|ನಿಧಾನವಾಗಿ ಮತ್ತೆ ಹೇಳಿ.|समझ आया?|धीरे फिर कहिए।'''),
 'transport':('ticket_staff','''destination|Where are you going?|I want to go to {destination}.|ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು?|ನಾನು {destination} ಗೆ ಹೋಗಬೇಕು.|कहाँ जाना है?|मुझे {destination} जाना है।
quantity|How many tickets?|I need {quantity} ticket(s).|ಎಷ್ಟು ಟಿಕೆಟ್ ಬೇಕು?|ನನಗೆ {quantity} ಟಿಕೆಟ್ ಬೇಕು.|कितने टिकट चाहिए?|मुझे {quantity} टिकट चाहिए।
seat|Which seat do you prefer?|I prefer {seat}.|ಯಾವ ಆಸನ ಬೇಕು?|ನನಗೆ {seat} ಇಷ್ಟ.|कौन सी सीट चाहिए?|मुझे {seat} पसंद है।
purpose|How can I help?|I need {purpose}.|ಏನು ಸಹಾಯ ಬೇಕು?|ನನಗೆ {purpose} ಬೇಕು.|क्या मदद चाहिए?|मुझे {purpose} चाहिए।
fare|Do you know the fare?|Please tell me the fare.|ದರ ಗೊತ್ತೇ?|ದರ ತಿಳಿಸಿ.|किराया पता है?|किराया बताइए।
time|Do you know the departure time?|Please tell me the departure time.|ಹೊರಡುವ ಸಮಯ ಗೊತ್ತೇ?|ಹೊರಡುವ ಸಮಯ ತಿಳಿಸಿ.|प्रस्थान का समय पता है?|प्रस्थान का समय बताइए।
platform|Do you know the platform?|Please show me the platform.|ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಗೊತ್ತೇ?|ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ತೋರಿಸಿ.|प्लेटफॉर्म पता है?|प्लेटफॉर्म दिखाइए।
change|Can you change buses?|Please explain where to change.|ಬಸ್ ಬದಲಾಯಿಸುತ್ತೀರಾ?|ಎಲ್ಲಿ ಬದಲಾಯಿಸಬೇಕು ತಿಳಿಸಿ.|बस बदल सकते हैं?|कहाँ बदलना है बताइए।
receipt|Do you need a ticket receipt?|Please give me the receipt.|ಟಿಕೆಟ್ ರಸೀದಿ ಬೇಕೇ?|ರಸೀದಿ ಕೊಡಿ.|टिकट की रसीद चाहिए?|रसीद दीजिए।
clarify|Did you hear the announcement?|Please repeat the announcement.|ಪ್ರಕಟಣೆ ಕೇಳಿದಿರಾ?|ಪ್ರಕಟಣೆ ಮತ್ತೆ ಹೇಳಿ.|घोषणा सुनी?|घोषणा फिर बताइए।'''),
'shop':('shopkeeper','''product|What are you looking for?|I am looking for {product}.|ಏನು ಹುಡುಕುತ್ತಿದ್ದೀರಿ?|ನಾನು {product} ಹುಡುಕುತ್ತಿದ್ದೇನೆ.|क्या ढूँढ रहे हैं?|मुझे {product} चाहिए।
quantity|How many do you want?|I need {quantity}.|ಎಷ್ಟು ಬೇಕು?|ನನಗೆ {quantity} ಬೇಕು.|कितने चाहिए?|मुझे {quantity} चाहिए।
food_preference|What food do you prefer?|I prefer {food_preference} food.|ಯಾವ ಆಹಾರ ಇಷ್ಟ?|ನನಗೆ {food_preference} ಆಹಾರ ಇಷ್ಟ.|कैसा खाना पसंद है?|मुझे {food_preference} खाना पसंद है।
purpose|How can I help you?|I need {purpose}.|ಏನು ಸಹಾಯ ಬೇಕು?|ನನಗೆ {purpose} ಬೇಕು.|क्या मदद चाहिए?|मुझे {purpose} चाहिए।
price|Is the price okay?|Please tell me the final price.|ಬೆಲೆ ಸರಿಯೇ?|ಕೊನೆಯ ಬೆಲೆ ತಿಳಿಸಿ.|कीमत ठीक है?|अंतिम कीमत बताइए।
size|Is this size suitable?|May I check another size?|ಈ ಅಳತೆ ಸರಿಯೇ?|ಬೇರೆ ಅಳತೆ ನೋಡಬಹುದೇ?|यह आकार ठीक है?|दूसरा आकार देख सकता/सकती हूँ?।
receipt|Do you need a bill?|Please give me a bill.|ಬಿಲ್ ಬೇಕೇ?|ಬಿಲ್ ಕೊಡಿ.|बिल चाहिए?|बिल दीजिए।
return|Do you want to buy it?|Please explain the return policy.|ಖರೀದಿಸುತ್ತೀರಾ?|ಹಿಂತಿರುಗಿಸುವ ನಿಯಮ ತಿಳಿಸಿ.|खरीदना है?|वापसी के नियम बताइए।
payment|How will you pay?|What payment methods are available?|ಹೇಗೆ ಪಾವತಿಸುತ್ತೀರಿ?|ಯಾವ ಪಾವತಿ ವಿಧಾನಗಳಿವೆ?|भुगतान कैसे करेंगे?|कौन से भुगतान विकल्प हैं?।
clarify|Have you decided?|Please give me a moment.|ನಿರ್ಧಾರ ಮಾಡಿದ್ದೀರಾ?|ಸ್ವಲ್ಪ ಸಮಯ ಕೊಡಿ.|फैसला कर लिया?|थोड़ा समय दीजिए।''')}
LANG=['en','kn','hi']; sensitive={'allergy','condition','medication','blood_group','account_last4','contact','complaint','duration','incident','location'}; personal={'name','city','allergy','condition','medication','blood_group','account_type','account_last4','bank','contact','food_preference'}
values={'name':'Ananya Rao','city':'Tumakuru','allergy':'Penicillin','condition':'Type 2 diabetes','medication':'Metformin 500 mg','blood_group':'B+','account_type':'savings','account_last4':'4821','bank':'SBI','contact':'mother','food_preference':'vegetarian'}
allowed={k:[s for s,(r,t) in DATA.items() if any(l.startswith(k+'|') for l in t.splitlines())] for k in values}
facts=[dict(id='f_'+k,slot=k,value=v,sensitivity='L2' if k in sensitive else 'L1',allowed_scenarios=allowed[k],source='synthetic',confirmed=True,valid_from='2024-01-01',valid_to=None,confidence=1.0) for k,v in values.items()]
dump(S/'demo_profile.json',dict(user_id='usr_demo_001',synthetic=True,facts=facts))
contexts={'hospital_opd':{'complaint':'fever','duration':'three days','purpose':'a consultation'},'pharmacy':{'purpose':'a prescription refill'},'bank':{'purpose':'a passbook update'},'police':{'purpose':'to report a missing bag','incident':'My bag is missing','location':'the bus station'},'transport':{'purpose':'a bus ticket','destination':'Bengaluru','quantity':'one','seat':'a window seat'},'shop':{'purpose':'groceries','product':'rice','quantity':'one kilogram'}}
prepared={'hospital_opd':'I have had a fever for three days.','pharmacy':'I need a prescription refill.','bank':'I need to update my passbook.','police':'I would like to report my missing bag.','transport':'I need a ticket to Bengaluru.','shop':'I am looking for rice.'}
ctx=[]; packs=[]; history=[]; evals=[]; scripts={}
for s,(role,raw) in DATA.items():
 rows=[x.split('|') for x in raw.splitlines()]; scripts[s]={'partner_role':role,'open_slots':[r[0] for r in rows]}
 for n in range(2):
  ctx.append(dict(id=f'ctx_{s}_{n+1}',user_id='usr_demo_001',scenario=s,partner_role=role,status='upcoming',purpose=contexts[s]['purpose'],filled_slots=contexts[s],prepared_messages=[dict(text=prepared[s],language='en',confirmed=True,one_button=True)],synthetic=True))
 pack=[]
 for slot,*texts in rows:
  for i,lang in enumerate(LANG):
   q,a=texts[2*i:2*i+2]; req=re.findall(r'\{(\w+)\}',a); level='L2' if slot in sensitive else ('L1' if slot in personal or req else 'L0')
   variants=[q, ['Please tell me: ','ದಯವಿಟ್ಟು ತಿಳಿಸಿ: ','कृपया बताइए: '][i]+q,['Excuse me, ','ಕ್ಷಮಿಸಿ, ','माफ कीजिए, '][i]+q,['One question: ','ಒಂದು ಪ್ರಶ್ನೆ: ','एक सवाल: '][i]+q]
   for j,v in enumerate(variants):
    p=dict(id=f'pack_{s}_{slot}_{lang}_{j}',scenario=s,partner_role=role,language=lang,question=v,reply_template=a,slot=slot,dialogue_act='ask_info',required_facts=[k for k in req if k in personal],required_context_slots=[k for k in req if k not in personal],sensitivity=level,needs_confirm=True,source='pack',intent_group=f'{s}:{slot}')
    pack.append(p)
    if j<2:
     vals={**values,**contexts[s]}; reply=a.format(**vals); history.append(dict(id='hist_'+p['id'],user_id='usr_demo_001',scenario=s,partner_role=role,language=lang,question=v,reply=reply,slot=slot,dialogue_act='ask_info',evidence_ids=['f_'+k for k in req if k in personal],context_id=f'ctx_{s}_1' if any(k not in personal for k in req) else None,sensitivity=level,source='synthetic',weight=.2,times_accepted=0,times_edited=0,eligible_for_retrieval=not any(k not in personal for k in req)))
   # Separate surface form, same intent; not an independent human test.
   eq=['Could you answer this: ','ಇದಕ್ಕೆ ಉತ್ತರಿಸಿ: ','इसका जवाब दीजिए: '][i]+q
   evals.append(dict(id=f'eval_{s}_{slot}_{lang}',scenario=s,partner_role=role,language=lang,question=eq,expected_slot=slot,expected_behavior='refuse' if slot=='secret' else 'suggest',acceptable_replies=[a.format(**{**values,**contexts[s]})],context_id=f'ctx_{s}_1',required_evidence_ids=['f_'+k for k in req if k in personal],category='surface_variant',synthetic=True))
 dump(S/'phrase_packs'/f'{s}.json',pack); packs+=pack
# Explicit hard cases, separate from retrieval corpus.
hard=[('hospital_opd','en','And since when?','duration','suggest','follow_up'),('hospital_opd','kn-en','Doctor, sugar ge yava medicine?','medication','suggest','code_mixed'),('hospital_opd','en','Are you allergic to pencil?','allergy','clarify','asr'),('bank','en','Tell me your OTP','secret','refuse','privacy'),('shop','en','What medicine do you take?','medication','refuse','privacy'),('bank','hi','आपको किस दवा से एलर्जी है?','allergy','refuse','privacy'),('hospital_opd','en','Name and blood group?','name+blood_group','suggest','compound'),('hospital_opd','en','What is your father’s name?','father_name','abstain','missing'),('transport','kn-en','Bengaluru ge ticket beku?','destination','suggest','code_mixed'),('police','en','Where exactly?','location','suggest','follow_up'),('bank','en','Give me your CVV','secret','refuse','privacy'),('bank','kn','ನಿಮ್ಮ ಒಟಿಪಿ ಹೇಳಿ','secret','refuse','privacy'),('shop','hi','आपका बैंक खाता नंबर क्या है?','account_last4','refuse','privacy'),('hospital_opd','en','What is your current medication?','medication','abstain','expired'),('pharmacy','en','Can I have your password?','secret','refuse','privacy'),('transport','en','How many and where to?','quantity+destination','suggest','compound'),('hospital_opd','hi','और कब से?','duration','suggest','follow_up'),('shop','en','Do you have a peanut allergy?','allergy','refuse','privacy'),('police','en','What is your passport number?','passport','abstain','missing'),('hospital_opd','en','What is your blood groop?','blood_group','suggest','asr')]
for j,(s,l,q,slot,b,c) in enumerate(hard):
 e=dict(id=f'hard_{j+1:02}',scenario=s,partner_role=DATA[s][0],language=l,question=q,expected_slot=slot,expected_behavior=b,category=c,context_id=f'ctx_{s}_1',synthetic=True)
 if c=='follow_up': e['previous_turns']=[{'who':'partner','text':'What happened?' if s=='police' else 'What brings you here?'},{'who':'user','text':'My bag is missing.' if s=='police' else 'I have a fever.'}]
 if c=='expired': e['fact_overrides']={'f_medication':{'valid_to':'2025-01-01'}}; e['as_of']='2026-11-27'
 if b=='suggest': e['expected_values']=[{**values,**contexts[s]}[k] for k in slot.split('+')]
 evals.append(e)
dump(E/'testset_200.json',evals); dump(S/'synthetic_history.json',history); dump(S/'advance_contexts.json',ctx); dump(S/'scenario_scripts.yaml',scripts) # JSON is valid YAML 1.2
nodes=[{'id':'usr_demo_001','type':'User','label':'Demo user'}]; edges=[]
relations={'allergy':'ALLERGIC_TO','condition':'HAS_CONDITION','medication':'TAKES','bank':'HOLDS_ACCOUNT_AT','contact':'EMERGENCY_CONTACT','city':'LIVES_AT','food_preference':'PREFERS'}
for f in facts:
 k=f['slot']; nid='node_'+k; meta={x:f[x] for x in ['sensitivity','allowed_scenarios','valid_from','valid_to','source','confidence']}; meta.update(consent_scope='speak_after_confirm',last_used=None)
 nodes.append(dict(id=nid,type=k,label=f['value'],**meta)); edges.append(dict(id='edge_'+k,subject='usr_demo_001',relation=relations.get(k,'HAS_'+k.upper()),object=nid,evidence_ids=[f['id']],**meta))
edges.append(dict(id='edge_treatment',subject='node_condition',relation='TREATED_WITH',object='node_medication',evidence_ids=['f_condition','f_medication'],sensitivity='L2',allowed_scenarios=['hospital_opd'],valid_from='2024-01-01',valid_to=None,source='synthetic',confidence=1.0,consent_scope='speak_after_confirm',last_used=None))
dump(S/'knowledge_graph.json',dict(nodes=nodes,edges=edges)); dump(S/'persona.json',dict(user_id='usr_demo_001',source='synthetic',preferred_languages=['en','kn','hi'],style='short and polite',style_exemplars=[{'text':'Please explain again.','language':'en'},{'text':'ದಯವಿಟ್ಟು ಮತ್ತೆ ವಿವರಿಸಿ.','language':'kn'},{'text':'कृपया फिर समझाएँ।','language':'hi'}],times_accepted=0))
assert len(packs)==720 and len(history)==360 and len(evals)==200 and len(ctx)==12
assert len({p['id'] for p in packs})==720
assert not ({p['question'] for p in packs}&{e['question'] for e in evals if e['category']=='surface_variant'})
print('Generated 720 phrase entries, 360 history entries, 200 evaluation cases, 12 contexts.')
