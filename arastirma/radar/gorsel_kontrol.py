"""Görsel istatistikler için küçük örneklerden hesaplanmış beklentiler."""
import unittest
import numpy as np

import gorsel
import saatlik


class GorselKontrol(unittest.TestCase):
    def test_zaman_ve_iki_temas(self):
        d = dict(T=np.arange(90),c=np.full(90,100.),hi=np.full(90,102.),l=np.full(90,98.),atr=np.full(90,.05))
        sonra = np.arange(89,-1,-1)
        # Giriş mumundaki temas, +73 sonrasındaki hareket ve kısa takvim dışarıda.
        d["hi"][1]=d["hi"][74]=130.
        o = gorsel.temas(d,sonra,[0,17])
        self.assertEqual((o["n"],o["sure"],o["takvim_disi"]),(1,1,1))
        d["hi"][73]=110.
        self.assertEqual(gorsel.temas(d,sonra,[0])["hedef"],1)
        d["l"][73]=90.
        o = gorsel.temas(d,sonra,[0])
        self.assertEqual((o["hedef"],o["stop"],o["ikisi"]),(0,1,1))
        sonra[0]=49
        self.assertEqual(gorsel.temas(d,sonra,[0])["eksik"],1)
        d["hi"][49]=110.
        self.assertEqual(gorsel.temas(d,sonra,[0])["hedef"],1)

    def test_degisim_kayip_ve_net(self):
        t,s=np.tile(np.arange(80),2),np.repeat([0,1],80)
        d=dict(T=t,s=s,c=np.full(160,100.),atr=np.full(160,.02),l=np.full(160,99.),hi=np.full(160,101.))
        _,sonra=saatlik.sureler(t,s)
        d["c"][24:26]=104.
        d["c"][104:106]=150.
        sonra[80]=17
        k=gorsel.grup(d,sonra,np.array([0,80]))
        self.assertEqual(k["yol"][17]["n"],2)
        self.assertEqual(k["yol"][18]["n"],1)
        self.assertAlmostEqual(k["yol"][24]["ort"],4.)
        self.assertEqual((k["n"],k["eksik"],k["ortak"]),(2,1,1))
        self.assertEqual(sum(k["dagilim"]),1)
        self.assertAlmostEqual(k["ort"],(1.04*.9985/1.0015-1)*100)
        self.assertEqual(gorsel.dagilim([-11.,-10.,-7.,-3.,-1.,0.,1.,3.,6.,11.]),[2,1,1,2,1,1,1,1])

    def test_vol_dun_kapanisina_kadar(self):
        m=[[i*24,0,0,0,100.+i,0] for i in range(35)]
        o=gorsel.oynakliklar(m)
        self.assertEqual(min(o),31*24)
        once=o[34*24]
        m[34][4]=1.
        self.assertEqual(gorsel.oynakliklar(m)[34*24],once)
        self.assertNotEqual(gorsel.oynakliklar(m)[35*24],o[35*24])
        del m[9]
        self.assertFalse(gorsel.oynakliklar(m))

    def test_esik_ayni_saati_kullanmaz(self):
        t = np.r_[1000+np.arange(99),1099,1099,1100,1100]
        d = dict(T=t,s=np.r_[np.zeros(100,int),1,0,1],semboller=["A","B"])
        def m(oran):
            return [[i*24,0,0,0,100.+oran*(i%2),0] for i in range(50)]
        o = gorsel.sakinlik(d, {"A":m(1.), "B":m(.1)},np.arange(len(t)))
        self.assertEqual(len(o["sinifsiz"]),101)
        self.assertIn(102,o["sakin"])
        self.assertEqual(sum(map(len,o.values())),len(t))


if __name__ == "__main__":
    unittest.main()
