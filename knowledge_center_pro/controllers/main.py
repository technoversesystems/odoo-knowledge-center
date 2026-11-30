from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request
from odoo.tools import consteq


class KnowledgePortal(http.Controller):

    def _render(self, template, values):
        Lang = request.env['res.lang']
        if hasattr(Lang, '_get_frontend'):  # 18+; older versions fill the language selector themselves
            values.setdefault('frontend_languages', Lang._get_frontend())
        else:
            values.setdefault('languages', [lg for lg in Lang.get_available() if lg[3]])
            values.setdefault('lang', request.env.context.get('lang') or 'en_US')
        return request.render(template, values)

    def _articles(self):
        return request.env['kc.article'].sudo().with_context(active_test=True)

    @http.route(['/knowledge', '/knowledge/section/<int:section_id>'], type='http', auth='public', sitemap=False)
    def kc_index(self, section_id=None, search='', **kw):
        Art = self._articles()
        dom = Art._kc_portal_domain(request.env.user)
        visible = Art.search(dom)
        if section_id:
            dom += [('section_id', 'child_of', section_id)]
        if search:
            dom += ['|', ('name', 'ilike', search), ('summary', 'ilike', search)]
        arts = Art.search(dom, limit=200)
        sections = visible.mapped('section_id').sorted('complete_name')
        return self._render('knowledge_center_pro.kc_portal_index', {
            'articles': arts, 'sections': sections, 'section': request.env['kc.section'].sudo().browse(section_id or []).exists(),
            'search': search, 'manuals': request.env['kc.manual'].sudo().search(request.env['kc.manual']._kc_portal_domain(request.env.user))})

    @http.route('/knowledge/<int:article_id>', type='http', auth='public', sitemap=False)
    def kc_article(self, article_id, access_token=None, **kw):
        Art = self._articles()
        art = Art.browse(article_id).exists()
        if not art or not art.active or art.is_template:
            raise NotFound()
        allowed = bool(Art.search_count(Art._kc_portal_domain(request.env.user) + [('id', '=', art.id)]))
        if not allowed and not (access_token and art.access_token and consteq(art.access_token, access_token)):
            raise NotFound()
        art.action_register_view()
        return self._render('knowledge_center_pro.kc_portal_article', {'article': art, 'token': access_token})

    @http.route('/knowledge/manual/<int:manual_id>', type='http', auth='public', sitemap=False)
    def kc_manual(self, manual_id, search='', **kw):
        M = request.env['kc.manual'].sudo()
        m = M.browse(manual_id).exists()
        if not m or not m.active or not M.search_count(M._kc_portal_domain(request.env.user) + [('id', '=', m.id)]):
            raise NotFound()
        if m.group_ids and not (m.group_ids & request.env.user.all_group_ids):
            raise NotFound()
        hits = []
        if search:
            q = search.lower()
            hits = [c for c in m._kc_chapters() if q in (c[1].title or '').lower() or q in (c[1].article_id.sudo().summary or '').lower()]
        return self._render('knowledge_center_pro.kc_portal_manual', {'m': m, 'search': search, 'hits': hits})
