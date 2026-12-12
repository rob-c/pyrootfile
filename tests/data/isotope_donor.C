// isotope-6.40.root, written by ROOT 6.40.04: an element made of isotopes, and a constant.
void isotope_donor()
{
   auto held = new TGeoManager("held", "what the table of elements belongs to");
   auto uranium = new TGeoElement("U", "enriched", 2);
   uranium->AddIsotope(new TGeoIsotope("U235", 92, 235, 235.04), 0.2);
   uranium->AddIsotope(new TGeoIsotope("U238", 92, 238, 238.05), 0.8);
   TFile file("isotope-6.40.root", "recreate");
   uranium->Write("uranium");
   held->AddProperty("yield", 1.5);
   held->Write();
}
