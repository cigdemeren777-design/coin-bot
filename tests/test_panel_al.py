import unittest
from unittest.mock import patch
import calistir as c


class PanelAl(unittest.TestCase):
    @patch("calistir.telegram",return_value=True)
    def test_yeni(self,tg):
        h={}
        x=dict(s="XUSDT",k="AL",filtre="N1-teyit-v1",sk=.5,tahmin=dict(an=3600,al=.00000362,hedef=.00000372,net=2.45))
        for k in ["AL","AL","BEKLE","AL"]:
            c.panel_al_gonder(h,[dict(x,k=k)],3700,True)
        self.assertEqual(tg.call_count,2)
        self.assertIn("Alış 0,00000362 · Hedef 0,00000372",tg.call_args.args[0])

    @patch("calistir.telegram",side_effect=[True,False,True])
    def test_grup(self,tg):
        h={}
        x=[dict(s=str(i),k="AL",filtre="N1-teyit-v1") for i in range(13)]
        c.panel_al_gonder(h,x,3600,True)
        self.assertEqual(len(h["TG_PANEL_AL"]),12)
        c.panel_al_gonder(h,x,3700,True)
        self.assertEqual(len(h["TG_PANEL_AL"]),13)
        c.panel_al_gonder({},x,3700,False)
        self.assertEqual(tg.call_count,3)
