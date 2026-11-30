from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestShopFaq(HttpCase):

    def test_product_faq(self):
        A = self.env['kc.article']
        pub = A.create({'name': 'How to assemble the desk', 'state': 'published', 'visibility': 'public', 'body': '<p>Use the hex key.</p>'})
        hidden = A.create({'name': 'Supplier cost notes', 'state': 'published'})
        p = self.env['product.template'].create({'name': 'KC Desk', 'is_published': True, 'sale_ok': True,
                                                 'kc_article_ids': [(6, 0, (pub | hidden).ids)]})
        r = self.url_open(p.website_url)
        self.assertEqual(r.status_code, 200)
        self.assertIn('How to assemble the desk', r.text)
        self.assertNotIn('Supplier cost notes', r.text)
