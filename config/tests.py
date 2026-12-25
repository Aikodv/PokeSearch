from django.contrib.staticfiles.views import serve
from django.test import RequestFactory, SimpleTestCase


class EstaticosTest(SimpleTestCase):
    def test_el_javascript_se_entrega_como_javascript(self):
        r = serve(RequestFactory().get("/"), "js/base.js", insecure=True)
        self.addCleanup(r.close)
        self.assertEqual(r.headers["Content-Type"].split(";")[0], "text/javascript")
