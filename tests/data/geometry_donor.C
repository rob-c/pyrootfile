void geo(){
  auto g = new TGeoManager("world","w");
  auto m = new TGeoMaterial("Al",26.98,13,2.7); auto mx=new TGeoMixture("Mix",2,1.); mx->AddElement(12,6,.5); mx->AddElement(1,1,.5);
  auto med=new TGeoMedium("Al",1,m); auto med2=new TGeoMedium("Mx",2,mx);
  auto top=g->MakeBox("TOP",med,100,100,100); g->SetTopVolume(top);
  std::vector<TGeoVolume*> v;
  v.push_back(g->MakeArb8("ARB",med,5)); v.push_back(g->MakePara("PARA",med,1,2,3,10,10,10)); v.push_back(g->MakeSphere("S",med,1,2,10,100,10,200));
  v.push_back(g->MakeTorus("T",med,10,1,2)); v.push_back(g->MakeTube("TU",med,1,2,3)); v.push_back(g->MakeTubs("TS",med,1,2,3,10,100));
  v.push_back(g->MakeEltu("EL",med,1,2,3)); v.push_back(g->MakeHype("HY",med,1,10,2,20,3)); v.push_back(g->MakeParaboloid("PB",med,1,2,3));
  v.push_back(g->MakeCtub("CT",med,1,2,3,10,100,0,0,-1,0,0,1)); v.push_back(g->MakeCone("CO",med,3,1,2,1,3)); v.push_back(g->MakeCons("CS",med,3,1,2,1,3,10,100));
  auto pc=g->MakePcon("PC",med,0,360,2); ((TGeoPcon*)pc->GetShape())->DefineSection(0,-1,1,2);((TGeoPcon*)pc->GetShape())->DefineSection(1,1,1,2); v.push_back(pc);
  auto pg=g->MakePgon("PG",med,0,360,6,2); ((TGeoPcon*)pg->GetShape())->DefineSection(0,-1,1,2);((TGeoPcon*)pg->GetShape())->DefineSection(1,1,1,2); v.push_back(pg);
  v.push_back(g->MakeTrd1("T1",med,1,2,3,4)); v.push_back(g->MakeTrd2("T2",med,1,2,3,4,5)); v.push_back(g->MakeTrap("TR",med,30,15,30,15,10,10,0,20,10,5,0)); v.push_back(g->MakeGtra("GT",med,30,15,30,10,15,10,10,0,20,10,5,0));
  auto x=g->MakeXtru("XT",med,2); double px[4]={0,0,1,1},py[4]={0,1,1,0}; ((TGeoXtru*)x->GetShape())->DefinePolygon(4,px,py); ((TGeoXtru*)x->GetShape())->DefineSection(0,-1);((TGeoXtru*)x->GetShape())->DefineSection(1,1); v.push_back(x);
  (new TGeoBBox("A",1,1,1)); (new TGeoTube("B",0,.5,2)); auto tr=new TGeoTranslation("tt",1,0,0); tr->RegisterYourself();
  v.push_back(new TGeoVolume("CMP",new TGeoCompositeShape("CMPs","A-B:tt"),med)); v.push_back(new TGeoVolume("CMP2",new TGeoCompositeShape("CMPu","A+B*A"),med));
  (new TGeoHalfSpace("HS",px,py)); v.push_back(new TGeoVolume("CMP3",new TGeoCompositeShape("CMPh","A*HS"),med));
  auto tl=new TGeoTessellated("TES",4); tl->AddFacet({0,0,0},{0,1,0},{1,0,0}); tl->AddFacet({0,0,0},{1,0,0},{0,0,1});tl->AddFacet({0,0,0},{0,0,1},{0,1,0});tl->AddFacet({1,0,0},{0,1,0},{0,0,1}); tl->CloseShape(); v.push_back(new TGeoVolume("TESv",tl,med));
  auto sc=new TGeoScale(1,2,3); v.push_back(new TGeoVolume("SCv",new TGeoScaledShape("SCs",new TGeoTube(1,2,3),sc),med2));
  auto rot=new TGeoRotation("r",10,20,30); int i=0;
  for (auto vv: v) { top->AddNode(vv,i+1, (i%3==0)?(TGeoMatrix*)new TGeoTranslation(5*i-50,0,0):(i%3==1)?(TGeoMatrix*)new TGeoCombiTrans(5*i-50,0,0,rot):(TGeoMatrix*)rot); i++; }
  top->AddNode(v[0],77,new TGeoHMatrix(*rot));
  auto d=g->MakeBox("DV",med,10,10,10); d->Divide("DVs",1,5,-10,4); top->AddNode(d,1);
  auto t2=g->MakeTube("DT",med,1,10,10); t2->Divide("DTs",2,6,0,60); top->AddNode(t2,1);
  auto t3=g->MakeTube("DR",med,1,10,10); t3->Divide("DRs",1,6,1,1); top->AddNode(t3,1);
  auto asmb=g->MakeVolumeAssembly("ASM"); asmb->AddNode(v[4],1); top->AddNode(asmb,1); 
  auto vm=g->MakeVolumeMulti("MULTI",med); 
  auto d2=g->MakeBox("DY",med,10,10,10); d2->Divide("DYs",2,5,-10,4); top->AddNode(d2,1); auto d3=g->MakeBox("DZ",med,10,10,10); d3->Divide("DZs",3,5,-10,4); top->AddNode(d3,1);
  g->CloseGeometry(); 
  {int k=g->AddTrack(0,11);g->GetTrack(k)->AddPoint(0,0,0,0);}
  g->Export("geo.root");
}
