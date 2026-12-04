import numpy as np, json, cv2
S=6.363; UC,VC=2250,2240
F=np.load('/tmp/w/lab_fill3.npy'); B=np.load('/tmp/w/gen/bridge_mask.npy')
H,W=F.shape
Z={0:0.0,1:0.15,2:0.05,5:0.05,6:0.10,10:0.10}
walk=np.isin(F,[2,5,6,10])|B
P=[
 ('patio_urbano','Patio Urbano',62,258,None),
 ('aguas_danzantes','Aguas Danzantes',98,150,None),
 ('bosque_lapachos','Bosque de Lapachos',-2,168,None),
 ('paseo_escultorico','Paseo Escultórico',-40,112,None),
 ('anfiteatro_inundable','Anfiteatro Inundable y Escenario Flotante «El Camalote»',-58,30,None),
 ('estar_norte','Estar',84,72,None),
 ('pabellon','Pabellón y Servicios',56,22,None),
 ('murales','Murales Colectivos',92,40,None),
 ('muelles','Muelles',60,-24,None),
 ('circuito_panoramico','Circuito Panorámico',0,-100,'bridge'),
 ('mirador_camalotal','Mirador del Camalotal',-46,-113,None),
 ('mirador_escultorico','Mirador Escultórico (+3,00)',29,-124,3.0),
 ('esculturas_fabriciano','Esculturas Fabriciano',-30,-150,None),
 ('san_expedito','San Expedito',-12,-226,None),
 ('laguna_reflejos','Laguna de los Reflejos',-92,-250,None),
 ('area_ecumenica','Área Ecuménica',-26,-288,None),
 ('paseo_artesanos','Paseo de Artesanos y Food Trucks',-112,-350,None),
 ('area_picnics','Área Picnics · Laguna del Encuentro',-35,-352,None),
 ('anfiteatro_todaro','Anfiteatro Todaro',-205,-398,None),
 ('area_limnologica','Área Limnológica',-72,-452,None),
 ('aula_abierta','Aula Abierta',-112,-518,None),
]
out=[]
ys,xs=np.where(walk)
for pid,name,x,y,zf in P:
    u=x*S+UC; v=-y*S+VC
    if zf=='bridge':
        by,bx=np.where(B); dd=(bx-u)**2+(by-v)**2; j=dd.argmin(); xs_,ys_=bx,by; zf=None
    else:
        xs_,ys_=xs,ys
    d=(xs_-u)**2+(ys_-v)**2; i=d.argmin()
    # prefer a pixel a bit inside the walkable area (dist transform)
    u2,v2=xs_[i],ys_[i]
    cls=int(F[v2,u2]); br=bool(B[v2,u2])
    z=zf if zf is not None else (0.50 if br else Z.get(cls,0.1))
    X=(u2-UC)/S; Y=-(v2-VC)/S
    out.append(dict(id=pid,name=name,x=round(float(X),2),y=round(float(Y),2),ground=z,eye=round(z+1.65,2),cls=cls,bridge=br,moved=round(float(np.sqrt(d[i]))/S,1)))
    print(pid,out[-1]['x'],out[-1]['y'],cls,br,out[-1]['moved'])
json.dump(out,open('/tmp/w/gen/points.json','w'),ensure_ascii=False,indent=1)
