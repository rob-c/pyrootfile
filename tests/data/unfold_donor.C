// Writes unfold-6.40.root, the donor of the TUnfoldBinning and TUnfoldBinningXML layouts:
//     root -b -q -l unfold_donor.C
// with a ROOT configured with unfold=ON. A scheme of each class, with a child, an axis, named
// bins and a weight, so every member ROOT streams has something in it.
#include "TF1.h"
#include "TFile.h"
#include "TUnfoldBinning.h"
#include "TUnfoldBinningXML.h"

void unfold_donor()
{
   TFile file("unfold-6.40.root", "RECREATE");
   TF1 weight("weight", "1+[0]*x", 0., 4.);
   weight.SetParameter(0, 0.5);
   TUnfoldBinning plain("plain");
   TUnfoldBinning *signal = plain.AddBinning("signal");
   signal->AddAxis("pt", 4, 0., 4., kFALSE, kTRUE);
   signal->SetBinFactorFunction(2., &weight);
   plain.AddBinning("side", 3, "a;b;c");
   plain.Write("plain");
   TUnfoldBinningXML described("described", 2, "x;y");
   described.Write("described");
   file.Close();
}
