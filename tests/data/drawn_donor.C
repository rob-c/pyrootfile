void donor(){
  TFile *f = TFile::Open("donor.root","RECREATE");
  auto g = new TGraphTime(2,0,0,1,1);
  g->Add(new TMarker(0.1,0.2,20),0); g->Add(new TArrow(0,0,1,1,0.02,"|>"),0,"opt"); g->Add(new TPaveLabel(.1,.1,.2,.2,"hi","brNDC"),0);
  g->Add(new TButton("a","b",.1,.1,.2,.2),1);
  g->Add(new TDiamond(.1,.1,.2,.2),1); g->Add(new TCurlyLine(.1,.1,.2,.2),1);g->Add(new TCurlyArc(.1,.1,.2,.2,.3),1);
  g->Add(new TCrown(.1,.1,.2,.2),1); g->Add(new TCutG("cc",4),1); g->Add(new TMathText(.1,.1,"x"),1); g->Add(new TPolyLine(3),1);
  g->Add(new TPaveLabel(),1); g->Add(new TGraphPolar(3),1); g->Add(new TGaxis(0,0,1,1,0,1),1);
  f->WriteObject(g,"g");
  new TGeometry("G","G");
  auto m=new TMaterial("M","M",1,1,1); auto mx=new TMixture("X","X",2); mx->DefineElement(0,1,1,1); mx->DefineElement(1,2,2,1);
  new TRotMatrix("R","R",90,0,90,90,0,0);
  auto b=new TBRIK("BRIK","BRIK","M",1,1,1); 
  new TTRD1("TRD1", "TRD1", "M", 200, 50, 100, 100); new TTRD2("TRD2", "TRD2", "M", 200, 50, 200, 50, 100);
  new TTRAP("TRAP", "TRAP", "M", 190, 0, 0, 60, 40, 90, 15, 120, 80, 180, 15); new TPARA("PARA", "PARA", "M", 100, 200, 200, 15, 30, 30);
  new TGTRA("GTRA", "GTRA", "M", 390, 0, 0, 20, 60, 40, 90, 15, 120, 80, 180, 15);
  new TTUBE("TUBE", "TUBE", "M", 150, 200, 400); new TTUBS("TUBS", "TUBS", "M", 80, 100, 100, 90, 235);
  new TCONE("CONE", "CONE", "M", 100, 50, 70, 120, 150); new TCONS("CONS", "CONS", "M", 50, 100, 100, 200, 300, 90, 270);
  new TSPHE("SPHE", "SPHE", "M", 25, 340, 45, 135, 0, 270); new TELTU("ELTU","ELTU","M",1,2,3); new TCTUB("CTUB","CTUB","M",1,2,3,0,90,0,0,-1,0,0,1);
  auto pc=new TPCON("PCON", "PCON", "M", 180, 270, 4); for(int i=0;i<4;i++)pc->DefineSection(i,i,1,2);
  auto pg=new TPGON("PGON", "PGON", "M", 180, 270, 8, 4); for(int i=0;i<4;i++)pg->DefineSection(i,i,1,2);
  auto x=new TXTRU("XTRU","XTRU","M",4,2); x->DefineVertex(0,0,0);x->DefineVertex(1,1,0);x->DefineVertex(2,1,1);x->DefineVertex(3,0,1);x->DefineSection(0,-1);x->DefineSection(1,1);
  auto n=new TNode("N","N","BRIK"); n->cd(); new TNode("N2","N2","TUBE",1,2,3,"R");
  gGeometry->Write("geometry");
  f->Close();
}
void geo(){
  TFile *f=0;
  gGeoManager=0; 
  auto geo=TGeoManager::Import("/Users/rcurrie/src/xrdroot/rootsrc-6.40/tutorials/visualisation/geom/gdml/opticalsurfaces.gdml");
  auto V=geo->GetMedium(0); auto med=(TGeoMedium*)geo->GetListOfMedia()->At(0);
}
