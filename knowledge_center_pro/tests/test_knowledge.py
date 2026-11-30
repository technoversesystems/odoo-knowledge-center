from odoo.exceptions import AccessError
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestKnowledge(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.A = cls.env['kc.article']
        user = cls.env.ref('base.group_user')
        editor = cls.env.ref('knowledge_center_pro.group_kc_editor')
        cls.reader = cls.env['res.users'].create({'name': 'Reader', 'login': 'kc_reader', 'groups_id': [(6, 0, [user.id])]})
        cls.reader2 = cls.env['res.users'].create({'name': 'Reader 2', 'login': 'kc_reader2', 'groups_id': [(6, 0, [user.id])]})
        cls.editor = cls.env['res.users'].create({'name': 'Editor', 'login': 'kc_editor', 'groups_id': [(6, 0, [user.id, editor.id])]})
        cls.root = cls.env['kc.section'].create({'name': 'Sales'})
        cls.sub = cls.env['kc.section'].create({'name': 'Returns', 'parent_id': cls.root.id})

    def test_sections_and_counts(self):
        self.assertEqual(self.sub.complete_name, 'Sales / Returns')
        self.A.create({'name': 'Return policy', 'section_id': self.sub.id, 'body': '<p>Customers can return items within <b>30 days</b>.</p>'})
        self.A.create({'name': 'Price list', 'section_id': self.root.id})
        self.assertEqual((self.root.article_count, self.sub.article_count), (2, 1))
        self.assertEqual(self.A.search([('name', '=', 'Return policy')]).summary, 'Customers can return items within 30 days.')

    def test_access(self):
        draft = self.A.with_user(self.reader).create({'name': 'My notes'})
        self.assertEqual(draft.author_id, self.reader)
        draft.write({'name': 'My notes 2'})
        with self.assertRaises(AccessError):
            self.A.with_user(self.reader2).browse(draft.id).read(['name'])
        pub = self.A.with_user(self.editor).create({'name': 'Handbook'})
        pub.action_publish()
        self.assertEqual(self.A.with_user(self.reader2).browse(pub.id).name, 'Handbook')
        with self.assertRaises(AccessError):
            self.A.with_user(self.reader2).browse(pub.id).write({'name': 'Hacked'})
        with self.assertRaises(AccessError):
            self.A.with_user(self.reader).browse(draft.id).unlink()

    def test_votes_and_views(self):
        a = self.A.with_user(self.editor).create({'name': 'FAQ', 'state': 'published'})
        ra = a.with_user(self.reader)
        ra.action_like()
        self.assertEqual((a.likes_count, ra.liked), (1, True))
        ra.action_dislike()
        self.assertEqual((a.likes_count, a.dislikes_count), (0, 1))
        ra.action_dislike()
        self.assertEqual(a.dislikes_count, 0)
        ra.action_register_view()
        ra.action_register_view()
        self.assertEqual(a.views_count, 2)

    def test_revisions_restore(self):
        a = self.A.with_user(self.reader).create({'name': 'Steps', 'body': '<p>one</p>'})
        a.write({'body': '<p>two</p>'})
        a.write({'section_id': self.root.id})
        self.assertEqual(a.revision_count, 2)
        first = a.revision_ids.filtered(lambda r: r.number == 1)
        first.action_restore()
        self.assertEqual(a.body, '<p>one</p>')
        self.assertEqual(a.revision_count, 3)
        with self.assertRaises(AccessError):
            self.env['kc.article.revision'].with_user(self.reader2).browse(first.id).read(['body'])

    def test_templates_and_favorites(self):
        a = self.A.with_user(self.editor).create({'name': 'Meeting notes', 'body': '<h2>Agenda</h2>'})
        tpl = self.A.browse(a.with_user(self.editor).action_save_as_template()['res_id'])
        self.assertTrue(tpl.is_template)
        new = self.A.browse(tpl.with_user(self.reader).action_use_template()['res_id'])
        self.assertEqual((new.is_template, new.author_id, new.body), (False, self.reader, '<h2>Agenda</h2>'))
        r = new.with_user(self.reader)
        r.is_favorite = True
        self.assertIn(new, self.A.with_user(self.reader).search([('is_favorite', '=', True)]))
        self.assertNotIn(new, self.A.with_user(self.reader2).search([('is_favorite', '=', True)]))
        r.is_favorite = False
        self.assertFalse(r.is_favorite)

    def test_bulk_and_print(self):
        tag = self.env['kc.tag'].create({'name': 'Policy'})
        arts = self.A.with_user(self.editor).create([{'name': 'Leave policy'}, {'name': 'Travel policy', 'section_id': self.root.id}])
        w = self.env['kc.article.bulk'].with_user(self.editor).with_context(active_ids=arts.ids).create(
            {'section_id': self.sub.id, 'add_tag_ids': [(6, 0, tag.ids)], 'publish': 'publish', 'follow': 'follow', 'favorite': 'add'})
        w.action_apply()
        self.assertEqual(set(arts.mapped('section_id').ids), {self.sub.id})
        self.assertEqual(set(arts.mapped('state')), {'published'})
        self.assertTrue(all(tag in a.tag_ids for a in arts))
        self.assertTrue(all(self.editor.partner_id in a.message_partner_ids for a in arts))
        self.assertEqual(self.A.with_user(self.editor).search_count([('is_favorite', '=', True), ('id', 'in', arts.ids)]), 2)
        html = self.env['ir.actions.report']._render_qweb_html('knowledge_center_pro.report_kc_article', arts.ids)[0].decode()
        self.assertIn('Contents', html)
        self.assertIn('Travel policy', html)
        act = self.root.action_print_articles()
        self.assertIn(act['type'], ('ir.actions.report', 'ir.actions.act_window'))  # act_window = company document layout wizard on first print

    def test_anywhere(self):
        m = self.env['ir.model']._get('res.partner')
        a = self.A.with_user(self.editor).create({'name': 'How to create a customer', 'body': '<p>Open Contacts.</p>', 'state': 'published', 'model_ids': [(6, 0, m.ids)]})
        self.A.with_user(self.editor).create({'name': 'Holiday list', 'state': 'published'})
        self.assertIn(a.id, [x['id'] for x in self.A.with_user(self.reader).kc_for_model('res.partner')])
        self.assertIn(a.id, [x['id'] for x in self.A.with_user(self.reader).kc_quick_search('customer')])
        partner = self.env['res.partner'].create({'name': 'Client'})
        comp = self.env['mail.compose.message'].with_user(self.reader).with_context(default_model='res.partner', default_res_ids=partner.ids).new({'body': '<p>Hello</p>'})
        comp.kc_article_ids = a
        comp._onchange_kc_articles()
        comp._onchange_kc_articles()
        self.assertEqual(str(comp.body).count('Open Contacts.'), 1)
        self.assertIn('Hello', str(comp.body))


@tagged('post_install', '-at_install')
class TestKnowledgePortal(HttpCase):

    def test_public_portal_and_share(self):
        A = self.env['kc.article']
        pub = A.create({'name': 'Public guide', 'state': 'published', 'visibility': 'public', 'body': '<p>Hello world</p>'})
        portal = A.create({'name': 'Partner guide', 'state': 'published', 'visibility': 'portal'})
        internal = A.create({'name': 'Secret process', 'state': 'published'})
        r = self.url_open('/knowledge')
        self.assertIn('Public guide', r.text)
        self.assertNotIn('Partner guide', r.text)
        self.assertNotIn('Secret process', r.text)
        self.assertEqual(self.url_open('/knowledge/%s' % pub.id).status_code, 200)
        self.assertEqual(self.url_open('/knowledge/%s' % internal.id).status_code, 404)
        internal.action_create_share_link()
        self.assertIn('access_token=', internal.share_url)
        r = self.url_open(internal.get_portal_url())
        self.assertEqual(r.status_code, 200)
        self.assertIn('Secret process', r.text)
        self.assertEqual(self.url_open('/knowledge/%s?access_token=wrong' % internal.id).status_code, 404)
        internal.action_reset_share_link()
        self.assertFalse(internal.share_url)
        user = self.env['res.users'].create({'name': 'Portal Joe', 'login': 'kc_portal', 'password': 'kc_portal_pw1',
                                             'groups_id': [(6, 0, [self.env.ref('base.group_portal').id])]})
        self.authenticate('kc_portal', 'kc_portal_pw1')
        r = self.url_open('/knowledge')
        self.assertIn('Partner guide', r.text)
        self.assertNotIn('Secret process', r.text)
        self.assertGreaterEqual(pub.views_count, 1)
        self.authenticate(None, None)
        man = self.env['kc.manual'].create({'name': 'Customer Guide', 'visibility': 'public', 'line_ids': [
            (0, 0, {'display_type': 'line_section', 'name': 'Basics', 'sequence': 1}),
            (0, 0, {'article_id': internal.id, 'sequence': 2})]})
        self.assertEqual([c[0] for c in man._kc_chapters()], ['1', '1.1'])
        r = self.url_open('/knowledge')
        self.assertIn('Customer Guide', r.text)
        r = self.url_open('/knowledge/manual/%s' % man.id)
        self.assertEqual(r.status_code, 200)
        self.assertIn('Secret process', r.text)
        man.visibility = 'internal'
        self.assertEqual(self.url_open('/knowledge/manual/%s' % man.id).status_code, 404)
        tag = self.env['kc.tag'].create({'name': 'Onboard'})
        pub.tag_ids = tag
        man.write({'tag_ids': [(6, 0, tag.ids)]})
        man.action_add_tagged()
        man.action_add_tagged()
        self.assertEqual(man.article_count, 2)
        self.assertEqual(pub.manual_count, 1)
        self.assertTrue(man.action_print())


class TestKnowledgeTour(TransactionCase):

    def test_tour_progress(self):
        A = self.env['kc.article']
        a1 = A.create({'name': 'Step one', 'state': 'published'})
        a2 = A.create({'name': 'Step two', 'state': 'published'})
        u = self.env['res.users'].create({'name': 'Learner', 'login': 'kc_learner',
                                          'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]})
        tour = self.env['kc.tour'].create({'name': 'Onboarding', 'user_ids': [(6, 0, u.ids)],
                                           'step_ids': [(0, 0, {'article_id': a1.id, 'sequence': 1}), (0, 0, {'article_id': a2.id, 'sequence': 2})]})
        tu = tour.with_user(u)
        self.assertEqual(tu.my_progress, 0)
        self.assertEqual(tu.action_continue()['res_id'], a1.id)
        res = a1.with_user(u).with_context(kc_tour_id=tour.id).action_confirm_read()
        self.assertEqual(res['res_id'], a2.id)
        a1.with_user(u).action_confirm_read()
        self.assertEqual(a1.read_count, 1)
        self.assertTrue(a1.with_user(u).is_read)
        self.assertEqual(tour.with_user(u).my_progress, 50)
        a2.with_user(u).action_confirm_read()
        self.assertEqual(tu.action_continue()['tag'], 'display_notification')
        self.assertEqual(tour.attendee_ids.progress, 100)
        tour.action_assign()
        self.assertFalse(tour.activity_ids)


class TestKnowledgeAI(TransactionCase):

    def test_ask_and_ai_tools(self):
        A = self.env['kc.article']
        ref = A.create({'name': 'Zebrafund policy', 'state': 'published', 'body': '<p>Zebrafunds are paid within 14 days.</p>'})
        A.create({'name': 'Holiday rules', 'state': 'published', 'body': '<p>Ask your manager.</p>'})
        ask = self.env['kc.ask'].create({'question': 'How is a zebrafund paid?'})
        ask.action_ask()
        self.assertIn(ref, ask.article_ids)
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_param('knowledge_center_pro.ai_provider', 'openai')
        icp.set_param('knowledge_center_pro.ai_key', 'test')
        with patch.object(type(A), '_kc_ai', return_value='{"answer": "Within 14 days [1].", "sources": [1, 9]}'):
            ask.action_ask()
        self.assertIn('14 days', ask.answer)
        self.assertEqual(ask.article_ids, ref)
        with patch.object(type(A), '_kc_ai', return_value='{"summary": "Refunds take 14 days.", "tags": ["Finance", "finance"], "html": "<h2>Hi</h2>"}'):
            ref.action_ai_summary()
            ref.action_ai_tags()
            ref.action_ai_draft()
        self.assertEqual(ref.ai_abstract, 'Refunds take 14 days.')
        self.assertEqual(ref.tag_ids.mapped('name'), ['Finance'])
        self.assertIn('Hi', ref.body)


class TestKnowledgeGovern(TransactionCase):

    def test_section_access_review_properties(self):
        from datetime import timedelta
        from odoo import fields
        A = self.env['kc.article']
        hr = self.env['res.groups'].create({'name': 'KC HR'})
        sec = self.env['kc.section'].create({'name': 'HR'})
        sub = self.env['kc.section'].create({'name': 'Payroll', 'parent_id': sec.id})
        sec.group_ids = hr
        self.assertEqual(sub.allowed_group_ids, hr)
        art = A.create({'name': 'Salary bands', 'state': 'published', 'section_id': sub.id})
        free = A.create({'name': 'Lunch menu', 'state': 'published'})
        u = self.env['res.users'].create({'name': 'Reader', 'login': 'kc_gov', 'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]})
        seen = A.with_user(u).search([('id', 'in', (art | free).ids)])
        self.assertEqual(seen, free)
        u.groups_id = [(4, hr.id)]
        self.assertEqual(A.with_user(u).search([('id', 'in', (art | free).ids)]), art | free)
        art.write({'review_months': 6, 'next_review_date': fields.Date.today() - timedelta(days=1)})
        self.assertIn(art, A.search([('review_due', '=', True)]))
        A._cron_review()
        A._cron_review()
        self.assertEqual(len(art._review_activities()), 1)
        art.action_mark_reviewed()
        self.assertFalse(art.review_due)
        self.assertFalse(art._review_activities())
        t = self.env['kc.type'].create({'name': 'Procedure', 'properties_definition': [{'name': 'risk', 'string': 'Risk', 'type': 'char'}]})
        art.write({'type_id': t.id, 'properties': {'risk': 'High'}})
        self.assertEqual({p['name']: p.get('value') for p in art.properties}['risk'], 'High')


class TestKnowledgeGaps(TransactionCase):

    def test_tag_access_tours_usage_archive(self):
        from datetime import timedelta
        from odoo import fields
        A = self.env['kc.article']
        cust = self.env['res.partner'].create({'name': 'Big Customer', 'is_company': True})
        contact = self.env['res.partner'].create({'name': 'Joe', 'parent_id': cust.id})
        portal = self.env['res.users'].create({'name': 'Joe', 'login': 'kc_gap_portal', 'partner_id': contact.id,
                                               'groups_id': [(6, 0, [self.env.ref('base.group_portal').id])]})
        tag = self.env['kc.tag'].create({'name': 'VIP', 'partner_ids': [(6, 0, cust.ids)],
                                         'model_ids': [(6, 0, self.env['ir.model']._get('res.partner').ids)]})
        art = A.create({'name': 'VIP price list', 'state': 'published', 'tag_ids': [(6, 0, tag.ids)]})
        other = A.create({'name': 'Internal only', 'state': 'published'})
        found = A.sudo().search(A._kc_portal_domain(portal) + [('id', 'in', (art | other).ids)])
        self.assertEqual(found, art)
        self.assertIn(art.id, [c['id'] for c in A.kc_for_model('res.partner', limit=50)])
        grp = self.env['res.groups'].create({'name': 'KC Sales'})
        u = self.env['res.users'].create({'name': 'Seller', 'login': 'kc_gap_u', 'groups_id': [(6, 0, [self.env.ref('base.group_user').id, grp.id])]})
        tour = self.env['kc.tour'].create({'name': 'Sales tour', 'group_ids': [(6, 0, grp.ids)], 'step_ids': [(0, 0, {'article_id': art.id})]})
        self.assertIn(u, tour.attendee_ids.user_id)
        tour.action_assign()
        self.assertIn(u, tour.user_ids)
        art.write({'body': '<p>v2</p>'})
        self.assertGreaterEqual(art.contributor_count, 1)
        other.archive_date = fields.Date.today() - timedelta(days=1)
        A._cron_review()
        self.assertFalse(other.active)
        comp = self.env['mail.compose.message'].with_context(default_model='res.partner', default_res_id=cust.id, default_composition_mode='comment').create(
            {'body': '<p>See this</p>', 'kc_article_ids': [(6, 0, art.ids)]})
        comp.action_send_mail()
        self.assertEqual(art.usage_count, 1)


class TestKnowledgeGaps2(TransactionCase):

    def test_selection_tag_print_activity(self):
        A = self.env['kc.article'].with_user(self.env.ref('base.user_admin'))
        tag = self.env['kc.tag'].create({'name': 'Basket tag'})
        a1 = A.create({'name': 'Basket one', 'state': 'published', 'tag_ids': [(6, 0, tag.ids)]})
        a2 = A.create({'name': 'Basket two', 'state': 'published'})
        (a1 | a2).action_select()
        self.assertTrue(a1.is_selected)
        self.assertEqual(A.search([('is_selected', '=', True), ('id', 'in', (a1 | a2).ids)]), a1 | a2)
        a2.action_unselect()
        self.assertEqual(A.search([('is_selected', '=', True), ('id', 'in', (a1 | a2).ids)]), a1)
        A.action_clear_selection()
        self.assertFalse(A.search_count([('is_selected', '=', True)]))
        self.assertTrue(tag.action_print_articles())
        act = self.env['mail.activity'].new({'kc_article_ids': [(6, 0, a1.ids)]})
        act._onchange_kc_articles()
        self.assertIn('/knowledge/%s' % a1.id, str(act.note))


class TestKnowledgeBlocks(TransactionCase):

    def test_insert_block(self):
        art = self.env['kc.article'].create({'name': 'Blocks', 'body': '<p>Body text</p>'})
        block = self.env.ref('knowledge_center_pro.block_info')
        w = self.env['kc.block.insert'].create({'article_id': art.id, 'block_id': block.id})
        w.action_insert()
        self.assertIn('Body text', art.body)
        self.assertIn('alert-info', art.body)
        self.assertLess(art.body.index('Body text'), art.body.index('alert-info'))
        self.assertGreaterEqual(self.env['kc.block'].search_count([]), 14)
