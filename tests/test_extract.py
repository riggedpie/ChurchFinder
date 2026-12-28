import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crawler"))
from extract import affiliation, belief, location_match, ministries, services

def pg(t, u="https://x.org/"): return [{"url": u, "title": "", "text": t}]
def T(t): s = services(pg(t)); return s and (s["sun"], s["sat"])
H = lambda h, m=0: h * 60 + m

class Belief(unittest.TestCase):
    def test_stated(self):
        for t in ("We believe the Bible is the inerrant Word of God.", "Scripture is the infallible rule for faith and practice",
                  "The Holy Bible has truth, without any mixture of error, for its matter.", "The Bible is our final authority in all matters",
                  "Creemos que la Biblia es la palabra de Dios, infalible"):
            self.assertIsNotNone(belief(pg(t)), t)
    def test_not_stated(self):
        for t in ("We love the Bible and it is inspired by God.", "We do not believe the Bible is inerrant.",
                  "Jesus is our final authority", "God's love is infallible", "Our web form is free of errors"):
            self.assertIsNone(belief(pg(t)), t)
    def test_quote_is_short(self):
        self.assertLessEqual(len(belief(pg("word " * 60 + "the Bible is inerrant " + "word " * 60))["quote"].split()), 14)

class Affiliation(unittest.TestCase):
    def test_bodies(self):
        self.assertEqual(affiliation("X", pg("A church of the Presbyterian Church in America"))["body"], "Presbyterian Church in America")
        self.assertIsNone(affiliation("First Presbyterian", pg("Part of the Presbyterian Church (USA)")))
        self.assertIsNone(affiliation("X", pg("We are no longer part of the Southern Baptist Convention")))

class Times(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(T("Sunday Worship 10:30 AM"), ([H(10, 30)], []))
        self.assertEqual(T("Join us Sundays at 9 & 11am"), ([H(9), H(11)], []))
        self.assertEqual(T("Services | Saturday 5:00 PM | Sunday 9:30, 11:15 AM"), ([H(9, 30), H(11, 15)], [H(17)]))
    def test_skips_classes_and_events(self):
        self.assertEqual(T("Sunday School 9:00 AM | Worship Service 10:15 AM"), ([H(10, 15)], []))
        self.assertEqual(T("Sunday | 9:15 AM Life Groups | 10:30 AM Worship"), ([H(10, 30)], []))
        self.assertEqual(T("Saturday 9 AM food pantry. Sunday worship 11:00 am"), ([H(11)], []))
        self.assertIsNone(T("Wednesday 6:30 PM Worship practice"))
        self.assertIsNone(T("Sunday, January 4 | 3:00 PM worship night"))
    def test_ranges(self):
        self.assertEqual(T("Sunday worship 10:00 - 11:30 AM"), ([H(10)], []))

    def test_layouts_seen_on_real_sites(self):
        for text, sun, sat in (
            ("Sunday Bible Class -9:30 a.m. | Worship-11:00 a.m. | Wednesday Night Bible Class - 6:30 pm", [H(11)], []),
            ("Service Times | Sunday Mornings | 10:00 AM | Equip Groups | 9:00 AM | Wednesday Evenings | 7 PM", [H(10)], []),
            ("Sundays Starting at 930am | Services are conducted in person", [H(9, 30)], []),
            ("Sunday Worship Experience @ 10: 30 a.m.", [H(10, 30)], []),
            ("Join us for Sunday Service at 10:00am | Bible Study Wednesdays | 7:00pm", [H(10)], []),
            ("In One Accord Service @ 10:30 am - Sunday Mornings | Prayer @ 10 am", [H(10, 30)], []),
            ("Worship Services | Sunday | 8:00 am or 10:30 am | AM Bible Classes | Sunday | 9:30 am", [H(8), H(10, 30)], []),
            ("Worship | Saturdays | Saturday Night Service 6:00 pm | Sundays | Contemporary 9:30 am | Traditional 11:00 am", [H(9, 30), H(11)], [H(18)]),
            ("Sunday | 9:15 AM | Life Groups | 10:30 AM | Worship", [H(10, 30)], []),
            ("Sunday @ 9:30 am | Saturday Morning: | Men's Group - 8:00 am", [H(9, 30)], []),
            ("Sunday Mornings | 9:30 Sunday School & 10:45 Worship Service | Wednesday Youth, AWANA", [H(10, 45)], []),
            ("Main Service: Sunday 10 AM to 12 Noon | Prayer: Mon – Fri, 7pm to 8pm", [H(10)], []),
            ("Join us on Sunday's @ 11am in-person", [H(11)], []),
            ("Bright Worship Center | Weekly Schedule | Sunday | 9:30 AM Sunday School | 11:00 AM Worship | Wednesday | 7:00 PM", [H(11)], []),
            ("Sunday 10:30am Wed. 7pm", [H(10, 30)], []),
            ("Worship with us | Saturdays 5 p.m. | Sundays 9, 10:15 & 11:30 a.m.", [H(9), H(10, 15), H(11, 30)], [H(17)]),
            ("Sunday worship 10:00 AM | read John 5:30 and Romans 8:28", [H(10)], []),
            ("9:45 AM Sunday | Bible Study | 11 AM Sunday | Worship | 7 PM Wednesday | Bible Study", [H(11)], []),
            ("Domingo às 11AM | Culto Sábado 7:30 PM", [H(11)], [H(19, 30)]),
            ("Domingos | 9:45-11:00am Escuela Dominical | 11:00am-12:00pm Servicio y adoración | 6:00 PM Servicio | Miércoles", [H(11), H(18)], []),
            ("HORARIOS DE SERVICIO | DOMINGOS | 10:00AM MIERCOLES | 7:30PM VIERNES | 7:30PM", [H(10)], []),
            ("Escuela Dominical, 9: 45 A.M. | Domingo, 11: 00 A.M . | Miércoles, 7: 00 P.M.", [H(11)], []),
            ("Sunday Mornings | Connect Groups - 10:00 am | Worship - 11:00 am | Sunday Evenings | 6:00 pm | Wednesday Evenings", [H(11), H(18)], []),
            ("SUNDAY SERVICES | EARLY | 9 - 10:30 am | LATE | 11 - 12:30 pm | OUR LOCATION", [H(9), H(11)], []),
            ("Sunday 9 & 11 am worship", [H(9), H(11)], []),
            ("We meet on Sundays at 10AM at Dowell Middle School in McKinney", [H(10)], []),
            ("Sunday Celebration...........................11:00 am | Sunday School.........9:30 am", [H(11)], []),
            ("Sunday Worship 10:45 AM | The first Sunday of every month at 2 p.m. | Dementia Friendly Worship", [H(10, 45)], []),
            ("Sunday Worship 10 AM | Saturday | 1:30 pm Intergenerational Women's Gathering", [H(10)], []),
        ): self.assertEqual(T(text), (sun, sat), text)
        self.assertIsNone(T("Monday-Saturday 9am-8pm"))

class Location(unittest.TestCase):
    L = {"phone": "+19725551234", "zip": "75001", "city": "Addison"}
    def test_match(self):
        self.assertEqual(location_match(self.L, pg("Call (972) 555-1234")), "yes")
        self.assertEqual(location_match(self.L, pg("131 Clark Road | Fort Plain, NY 13339")), "no")
        self.assertEqual(location_match(self.L, pg("Welcome home")), "unsure")
        self.assertEqual(location_match(self.L, pg("Addison Church, Huntersville, NC. | 704-949-2292")), "no")
        near = lambda listing, z: z.startswith("750")
        self.assertEqual(location_match(self.L, pg("1 Main St, Katy, TX 77449"), near), "no")
        self.assertEqual(location_match(self.L, pg("1 Main St, Plano, TX 75023"), near), "unsure")

class Ministries(unittest.TestCase):
    def test_tags(self):
        m, d = ministries(pg("Life Groups, senior adults, pickleball"), [["https://x.org/groups", "Groups"], ["https://x.org/service-times", ""]])
        self.assertIn("groups", m["focus"]); self.assertIn("seniors", m["ages"]); self.assertIn("sports", m["interests"]); self.assertEqual(d, ["groups"])
        self.assertNotIn("recovery", ministries(pg("We believe in the regeneration of the sinner"))[0]["support"])

if __name__ == "__main__": unittest.main()
