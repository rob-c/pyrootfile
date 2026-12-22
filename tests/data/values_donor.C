// The classes of values and of drawings ROOT 6.40.04 wrote into values-6.40.root:
//     root -l -b -q 'values_donor.C("values-6.40.root")'
void values_donor(const char *name = "values-6.40.root")
{
   TFile f(name, "RECREATE");
   auto put = [&](const char *key, TObject *o) { f.WriteTObject(o, key); };
   put("cut", new TCut("c", "x>1"));
   put("vector2", new TVector2(1, 2));
   auto rotation = new TRotation;
   rotation->RotateX(0.5);
   put("rotation", rotation);
   put("lorentz", new TLorentzRotation(*rotation));
   put("quaternion", new TQuaternion(1, 2, 3, 4));
   auto events = new TEventList("events", "t");
   events->Enter(3);
   events->Enter(5);
   put("events", events);
   auto line = new TPolyLine3D(2);
   line->SetPoint(0, 1, 2, 3);
   put("line3d", line);
   auto marks = new TPolyMarker3D(2);
   marks->SetPoint(0, 1, 2, 3);
   put("marker3d", marks);
   put("box3d", new TMarker3DBox(0, 0, 0, 1, 1, 1, 0, 0));
   put("symmetric", new TMatrixDSym(2));
   put("symmetricf", new TMatrixFSym(2));
   put("sparse", new TMatrixDSparse(2, 2));
   put("vectorf", new TVectorF(2));
   put("arc", new TArc(0, 0, 1));
   auto flat = new TPolyMarker(2);
   flat->SetPoint(0, 1, 2);
   put("marker", flat);
   put("exec", new TExec("a", "b"));
   put("paves", new TPavesText(0, 0, 1, 1));
   put("pie", new TPie("p", "t", 2));
   auto legend = new TLegend(0, 0, 1, 1);
   legend->AddEntry(new TNamed("a", "b"), "label", "l");
   legend->AddEntry((TObject *)nullptr, "none", "");
   put("legend", legend);
   put("watch", new TStopwatch());
   f.WriteObject(new TTimeStamp(), "stamp");
   f.Close();
}
