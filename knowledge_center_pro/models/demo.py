"""Demo knowledge base (loaded with demo data, or by hand: env['kc.article']._kc_demo())."""
from datetime import timedelta

from odoo import api, fields, models

ARTICLES = [
    ('Sales', 'How to create a quotation', ['Sales', 'How-to'],
     '<h2>Steps</h2><ol><li>Open Sales and click <b>New</b>.</li><li>Pick the customer and add products.</li>'
     '<li>Check discounts and payment terms.</li><li>Click <b>Send by Email</b>.</li></ol><p>Quotes expire after 30 days.</p>'),
    ('Sales', 'Discount approval rules', ['Sales', 'Policy'],
     '<p>Discounts up to <b>10%</b> need no approval. 10-20% need the sales manager. Above 20% need a director.</p>'),
    ('Support', 'Refund policy', ['Support', 'Policy', 'Customers'],
     '<p>Customers can ask for a refund within <b>30 days</b>. Refunds are paid within 14 days to the original payment method.</p>'),
    ('Support', 'Answering a support ticket', ['Support', 'How-to'],
     '<h2>Golden rules</h2><ul><li>Reply within 4 working hours.</li><li>Greet the customer by name.</li>'
     '<li>Link a knowledge article when it answers the question.</li></ul>'),
    ('Support', 'Shipping times by country', ['Support', 'Customers'],
     '<p>Local: 1-2 days. Region: 3-5 days. International: 7-14 days.</p>'),
    ('HR', 'Leave request process', ['HR', 'How-to'],
     '<p>Request leave in Time Off at least <b>2 weeks</b> before. Your manager approves within 3 days.</p>'),
    ('HR', 'Working from home policy', ['HR', 'Policy'],
     '<p>Staff may work from home 2 days a week after probation. Be online during core hours 10:00-16:00.</p>'),
    ('HR / Onboarding', 'Welcome to the company', ['HR', 'Onboarding'],
     '<p>Welcome! This tour shows you our tools, rules and who to ask. Read each article and confirm.</p>'),
    ('HR / Onboarding', 'Your first week', ['HR', 'Onboarding'],
     '<ul><li>Day 1: laptop, accounts, team lunch.</li><li>Day 2-3: shadow a colleague.</li><li>Day 5: meet your manager.</li></ul>'),
    ('IT', 'Reset your password', ['IT', 'How-to'],
     '<p>Click <b>Reset password</b> on the login page. The link is valid for 24 hours.</p>'),
    ('IT', 'Security rules for laptops', ['IT', 'Policy', 'Onboarding'],
     '<ul><li>Lock your screen when you leave.</li><li>Never share passwords.</li><li>Report lost devices at once.</li></ul>'),
]


class KcArticle(models.Model):
    _inherit = 'kc.article'

    @api.model
    def _kc_demo(self):
        if self.search_count([('name', '=', 'Refund policy')]):
            return False
        Sec, Tag = self.env['kc.section'], self.env['kc.tag']
        secs, tags = {}, {}

        def section(path):
            if path not in secs:
                parent, _sep, name = path.rpartition(' / ')
                secs[path] = Sec.create({'name': name, 'parent_id': section(parent).id if parent else False})
            return secs[path]

        colors = iter(range(1, 12))
        arts = self.browse()
        for i, (sec, name, tg, body) in enumerate(ARTICLES):
            for t in tg:
                tags.setdefault(t, Tag.create({'name': t, 'color': next(colors, 0)}))
            arts |= self.create({'name': name, 'section_id': section(sec).id, 'body': body, 'state': 'published',
                                 'tag_ids': [(6, 0, [tags[t].id for t in tg])], 'views_count': 120 - i * 9,
                                 'visibility': 'public' if 'Customers' in tg else 'internal'})
        by = {a.name: a for a in arts}
        by['Working from home policy'].write({'review_months': 6, 'next_review_date': fields.Date.today() - timedelta(days=3)})
        self.create({'name': 'Meeting notes', 'is_template': True, 'body': '<h2>Attendees</h2><p></p><h2>Decisions</h2><p></p><h2>Next steps</h2><p></p>'})
        self.create({'name': 'New pricing FAQ (draft)', 'section_id': secs['Sales'].id, 'body': '<p>Draft answers for the new price list.</p>'})
        self.env['kc.manual'].create({'name': 'Employee Handbook', 'description': 'Everything a new colleague needs.', 'line_ids': [
            (0, 0, {'display_type': 'line_section', 'name': 'Welcome', 'sequence': 1}),
            (0, 0, {'article_id': by['Welcome to the company'].id, 'sequence': 2}),
            (0, 0, {'article_id': by['Your first week'].id, 'sequence': 3}),
            (0, 0, {'display_type': 'line_section', 'name': 'Rules', 'sequence': 4}),
            (0, 0, {'article_id': by['Leave request process'].id, 'sequence': 5}),
            (0, 0, {'article_id': by['Working from home policy'].id, 'sequence': 6}),
            (0, 0, {'article_id': by['Security rules for laptops'].id, 'sequence': 7})]})
        self.env['kc.manual'].create({'name': 'Customer Help Center', 'visibility': 'public', 'line_ids': [
            (0, 0, {'article_id': by['Refund policy'].id, 'sequence': 1}),
            (0, 0, {'article_id': by['Shipping times by country'].id, 'sequence': 2})]})
        admin = self.env.ref('base.user_admin', raise_if_not_found=False) or self.env.user
        self.env['kc.tour'].create({'name': 'New employee onboarding', 'user_ids': [(6, 0, admin.ids)], 'step_ids': [
            (0, 0, {'article_id': by[n].id, 'sequence': s}) for s, n in enumerate(
                ['Welcome to the company', 'Your first week', 'Security rules for laptops', 'Leave request process'], 1)]})
        (by['Welcome to the company'] | by['Your first week']).with_user(admin).action_confirm_read()
        return True
