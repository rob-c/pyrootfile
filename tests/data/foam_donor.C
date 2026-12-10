// Writes foam-6.40.root, the donor of the TFoam, TFoamCell and TFoamMaxwt layouts:
//     root -b -q -l foam_donor.C
// A small foam, built and sampled, so every member ROOT streams has something in it.
#include "TFile.h"
#include "TFoam.h"
#include "TRandom3.h"

Double_t Slope(Int_t, Double_t *x) { return x[0] * x[0] * x[1]; }

void foam_donor()
{
   TFile file("foam-6.40.root", "RECREATE");
   TRandom3 random(4357);
   TFoam foam("FoamX");
   foam.SetkDim(2);
   foam.SetnCells(6);
   foam.SetnSampl(20);
   foam.SetChat(0);
   foam.SetRhoInt(Slope);
   foam.SetPseRan(&random);
   foam.Initialize();
   for (Int_t event = 0; event < 5; ++event) foam.MakeEvent();
   foam.Write("FoamX");
   file.Close();
}
