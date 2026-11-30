from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    kc_article_ids = fields.Many2many('kc.article', 'kc_product_article_rel', 'product_tmpl_id', 'article_id', string='FAQ articles',
                                      domain=[('state', '=', 'published'), ('is_template', '=', False)],
                                      help='Shown as FAQ on the product page for visitors who may read them.')

    def _kc_shop_articles(self):
        self.ensure_one()
        Art = self.env['kc.article'].sudo()
        return Art.search(Art._kc_portal_domain(self.env.user) + [('id', 'in', self.sudo().kc_article_ids.ids)])
