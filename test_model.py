from agent.agent import ask,build_messages,parse_response,Image,base64,io
from PIL import ImageDraw
im=Image.new('RGB',(640,480),'white')
ImageDraw.Draw(im).rectangle((410,260,510,340),fill='blue')
buf=io.BytesIO()
im.save(buf,format='PNG')
q=build_messages("Click the center of the blue rectangle.",[base64.b64encode(buf.getvalue()).decode()],[],[])
reply=ask(q)
print(reply)
action=parse_response(reply,(0.64,0.48))
print(action)
x,y=action['actions'][0]['mouse']['left_click']
assert 410<=x<=510 and 260<=y<=340,action
print("PASS: predicted click inside rectangle")
