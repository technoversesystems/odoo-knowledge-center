"""Knowledge everywhere: articles linked to document types, quick search for the systray, articles inside e-mails."""
from markupsafe import Markup

from odoo import api, fields, models


class KcArticle(models.Model):
    _inherit = 'kc.article'

    model_ids = fields.Many2many('ir.model', 'kc_article_model_rel', 'article_id', 'model_id', string='Show on',
                                 domain=[('transient', '=', False)], ondelete='cascade',
                                 help='The article is suggested in the Knowledge menu (top bar) when these documents are open.')

    def _kc_card(self):
        return [{'id': a.id, 'name': a.name, 'section': a.section_id.complete_name or '', 'summary': (a.summary or '')[:140]} for a in self]

    @api.model
    def kc_quick_search(self, query='', limit=8):
        dom = [('is_template', '=', False)]
        if query:
            dom += ['|', '|', ('name', 'ilike', query), ('summary', 'ilike', query), ('tag_ids.name', 'ilike', query)]
        return self.search(dom, limit=limit, order='views_count desc, write_date desc')._kc_card()

    @api.model
    def kc_for_model(self, model, limit=6):
        if not model:
            return []
        rec = self.env['ir.model'].sudo()._get(model)
        if not rec:
            return []
        return self.search([('model_ids', 'in', rec.ids), ('is_template', '=', False)], limit=limit)._kc_card()


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    kc_article_ids = fields.Many2many('kc.article', 'kc_compose_article_rel', string='Knowledge articles')
    kc_attach_pdf = fields.Boolean('Attach articles as PDF')

    @api.onchange('kc_article_ids', 'kc_attach_pdf')
    def _onchange_kc_articles(self):
        if self.kc_attach_pdf:
            self._kc_attach_pdfs()
        else:
            self._kc_insert_text()

    def _kc_insert_text(self):
        """Append the content of the chosen articles that are not in the body yet."""
        body = self.body or Markup('')
        for a in self.kc_article_ids._origin or self.kc_article_ids:
            marker = 'data-kc-article="%s"' % a.id
            if marker not in body:
                body += Markup('<div %s><h3>%s</h3>%s</div>') % (Markup(marker), a.name, a.body or Markup(''))
        self.body = body

    def _kc_attach_pdfs(self):
        Att = self.env['ir.attachment']
        report = self.env.ref('knowledge_center_pro.kc_article_report').sudo()
        names = set(self.attachment_ids.mapped('name'))
        for a in self.kc_article_ids._origin or self.kc_article_ids:
            name = '%s.pdf' % a.name
            if name in names:
                continue
            pdf = report._render_qweb_pdf(report.report_name, [a.id])[0]
            att = Att.create({'name': name, 'raw': pdf, 'mimetype': 'application/pdf', 'res_model': 'mail.compose.message', 'res_id': 0})
            self.attachment_ids = [(4, att.id)]
