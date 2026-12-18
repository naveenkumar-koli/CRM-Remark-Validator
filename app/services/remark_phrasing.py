"""Rephrase common remark structures while carrying their details forward."""

from __future__ import annotations

import re

_ROLE = (
    r"(?:customer|client|prospect|buyer|vendor|partner|operator|receptionist|switchboard operator|"
    r"engineer|manager|administrator|analyst|finance team|IT team|legal team|sales team|project team)"
)
_PERSON = (
    rf"(?:I|we|you|they|he|she|(?:the |our |your )?{_ROLE}"
    r"|(?!(?:I|we|you|they|he|she|it)\b)(?-i:[A-Z][\w'-]*(?: [A-Z][\w'-]*){0,2}))"
)
_TAIL = r"(?P<detail>(?:(?!\.[ \t])[^!?;])+?)"
_BARE_TOPIC = re.compile(
    r"\b(about|on|with|for|review|check|send|confirm|discuss|update) "
    r"(project team|project|proposal|quote|quotation|contract|invoice|account|issue|report|schedule|budget|delivery window)"
    r"(?=$| (?:today|tomorrow|yesterday|next |before |after |by |on |with |from ))"
)
_POSSESSIVE = {'i': 'my', 'we': 'our', 'you': 'your', 'they': 'their', 'he': 'his', 'she': 'her'}
_OBJECT_PRONOUN = {'i': 'me', 'we': 'us', 'you': 'you', 'they': 'them', 'he': 'him', 'she': 'her'}
_INCOMPLETE_END = re.compile(r"\b(?:a|an|the|to|with|for|on|about|by|before|after|if|and|or|but)$", re.IGNORECASE)
_ACTION = re.compile(rf"(?:(?P<actor>{_PERSON}) )?(?P<modal>need(?:s)? to|should|have to|has to) {_TAIL}", re.IGNORECASE)
_FOLLOW_UP = re.compile(r"follow[- ]up (?P<relation>about|on|with|regarding) (?P<topic>.+)", re.IGNORECASE)
_REQUEST = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<verb>needs?|wants?|would like|prefers?|would prefer|(?:am|is|are) looking for) {_TAIL}",
    re.IGNORECASE,
)
_POLITE_QUESTION = re.compile(rf"(?:can|could|would) you (?:please )?{_TAIL}\??", re.IGNORECASE)
_POLITE_REQUEST = re.compile(rf"please {_TAIL}", re.IGNORECASE)
_NECESSITY_QUESTION = re.compile(rf"(?:do|does) (?P<actor>{_PERSON}) need to {_TAIL}\??", re.IGNORECASE)
_STATUS_QUESTION = re.compile(rf"what is the status of {_TAIL}\??", re.IGNORECASE)
_WAITING = re.compile(rf"(?:(?P<actor>{_PERSON}) (?P<aux>is|am|are) )?(?:waiting for|awaiting) {_TAIL}", re.IGNORECASE)
_REVIEW = re.compile(rf"(?P<actor>{_PERSON}) (?P<aux>is|am|are) reviewing {_TAIL}", re.IGNORECASE)
_DECLINED_INTEREST = re.compile(rf"(?P<actor>I|we|(?:the )?(?:customer|client|prospect)) (?:(?:is|am|are) )?not interested(?: in {_TAIL})?", re.IGNORECASE)
_DISCUSSION = re.compile(rf"(?:(?P<actor>{_PERSON}) )?(?:spoke|talked) with (?P<contact>[^.!?;]+?) (?:about|regarding) {_TAIL}", re.IGNORECASE)
_FOLLOW_UP_STATUS = re.compile(r"(will follow[- ]up|follow[- ]up (?:is )?required|follow[- ]up (?:is )?needed)", re.IGNORECASE)
_FOLLOW_UP_INTENT = re.compile(r"(?:(?P<actor>I|we) )?will follow[- ]up (?P<detail>[^.!?;]+)", re.IGNORECASE)
_FOLLOW_UP_COMMAND = re.compile(r"follow up (?P<detail>(?:about|on|with|regarding) [^.!?;]+)", re.IGNORECASE)
_CALLBACK = re.compile(r"(?:call back|callback) (?P<detail>(?:today|tomorrow|next|on|after|before|by|at)\b[^.!?;]*)", re.IGNORECASE)
_REPORTED_REQUEST = re.compile(rf"(?P<actor>{_PERSON}) asked (?P<recipient>me|us|them|him|her|the [\w'-]+(?: [\w'-]+){{0,2}}) to {_TAIL}", re.IGNORECASE)
_INQUIRY = re.compile(rf"(?:(?P<actor>{_PERSON}) )?asked about {_TAIL}", re.IGNORECASE)
_FUTURE_ACTION = re.compile(rf"(?:(?P<actor>{_PERSON}) )?(?P<modal>will|plan to|plans to|intend to|intends to) {_TAIL}", re.IGNORECASE)
_CONTINUATION = re.compile(r"\b(?:and|but|while) (?:I|we|you|they|he|she)\b", re.IGNORECASE)
_REQUEST_ACTION = re.compile(r"^(?:arrange|attach|call|check|confirm|deliver|email|explain|forward|hold|include|notify|provide|review|send|share|update|add|remove|schedule|reschedule)\b", re.IGNORECASE)
_NEGATIVE_ACTION = re.compile(rf"(?P<actor>{_PERSON}) (?P<modal>cannot|can not|can't|does not need to|do not need to|doesn't need to|don't need to) {_TAIL}", re.IGNORECASE)
_READINESS = re.compile(rf"(?P<actor>{_PERSON}) (?:(?P<aux>is|am|are) )?not ready to {_TAIL}", re.IGNORECASE)
_CONDITION = re.compile(rf"(?P<actor>{_PERSON}) can (?:only (?P<before>[^.!?;]+?)|(?P<after>[^.!?;]+?) only) if {_TAIL}", re.IGNORECASE)
_CONCERN = re.compile(rf"(?P<actor>{_PERSON}) (?P<verb>raised|expressed) (?P<concern>concerns|a concern) about {_TAIL}", re.IGNORECASE)
_NO_RESPONSE = re.compile(rf"(?:(?P<actor>{_PERSON}) )?reached out(?P<contact>[^.!?;]*?)(?:,? but|,) no response", re.IGNORECASE)
_CONTRACTIONS = {"i'm": 'I am', "we're": 'we are', "they're": 'they are', "you're": 'you are'}
_SHARED_CONTRAST = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<first>(?:noted|mentioned|raised|reported|discussed|liked|reviewed) [^.!?;]+?)"
    r",? but (?P<second>(?:gave no|received no|did not|has not|have not) [^.!?;]+)",
    re.IGNORECASE,
)
_CONTRAST = re.compile(r"(?P<first>[^.!?;,]+?),? but (?P<second>[^.!?;,]+)", re.IGNORECASE)
_CLAUSE_ACTOR = rf"(?:{_PERSON}|the (?:[\w'-]+ ){{0,5}}[\w'-]+)"
_REPORTED_AVAILABILITY = re.compile(
    rf"(?P<speaker>{_PERSON}) (?P<verb>said|reported|mentioned|noted) (?:that )?"
    rf"(?P<available>{_CLAUSE_ACTOR} can [^.!?;,]+?),? but "
    rf"(?P<pending>{_CLAUSE_ACTOR}) (?P<aux>is|are) (?:waiting for|awaiting) (?P<condition>[^.!?;,]+)",
    re.IGNORECASE,
)
_REPORTED_STATEMENT = re.compile(
    rf"(?P<speaker>{_PERSON}|(?:Mr|Ms|Mrs|Dr)\. (?-i:[A-Z][\w'-]*(?: [A-Z][\w'-]*)?)) "
    r"said (?:that )?(?P<detail>[\w'-]+(?: [\w'-]+){0,7} "
    r"(?:can|could|will|would|may|might|is|are|was|were|has|had) [^.!?;]+)",
    re.IGNORECASE,
)
_ATTRIBUTED_OUTCOME = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<outcome>(?:approved|rejected|declined|did not|has not)\b.+)", re.IGNORECASE,
)
_UNLESS = re.compile(r"(?P<actor>I|we|you|they|he|she) will not (?P<action>[^.!?;,]+?) unless (?P<condition>[^.!?;,]+)", re.IGNORECASE)
_DECISION = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<verb>is|are) targeting (?P<goal>[^.!?;,]+)", re.IGNORECASE,
)
_CONDITIONAL = re.compile(rf"(?P<actor>{_PERSON}) (?P<modal>may|will|can|would) (?P<action>[^.!?;,]+?) if (?P<condition>[^.!?;,]+)", re.IGNORECASE)
_EXPECTED_COMPLETION = re.compile(
    r"(?P<item>[^.!?;,]+?) (?P<aux>is|are) (?:expected|anticipated) to be (?:finished|completed|complete)"
    r" (?P<timing>by [^.!?;,]+)",
    re.IGNORECASE,
)
_NO_TWO_ALIKE = re.compile(
    r"No two (?P<group>(?:[\w-]+ ){0,4}[\w-]+) (?P<action>(?:are|were) [^.!?;,]+?) in the same (?:way|manner)",
    re.IGNORECASE,
)
_KEEP_EXCLUDED = re.compile(r"Keep (?P<item>[^.!?;,]+?) excluded until (?P<condition>[^.!?;,]+)", re.IGNORECASE)
_TIMED_OUTCOME = re.compile(
    r"(?P<event>(?:(?:the|a|an) )?(?:[\w-]+ ){0,3}(?:match|session|workshop|trial|meeting|game|call|pilot)) "
    r"ended (?P<outcome>in [^.!?;,]+?) (?P<time>yesterday|today|last week)", re.IGNORECASE,
)
_LIKED_WITH_ISSUE = re.compile(
    rf"(?P<actor>{_PERSON}) liked (?P<item>[^.!?;,]+?),? but (?P<topic>reporting|billing|login|delivery|setup|performance) issue",
    re.IGNORECASE,
)

_HINDI_CONTRAST = re.compile(r"(?P<first>[^.!?;,]+? se baat hui),? (?:but|lekin|par) (?P<second>[^.!?;,]+)", re.IGNORECASE)
_HINDI_REPORTED = re.compile(rf"(?P<actor>{_ROLE}|(?-i:[A-Z][\w'-]*)) (?:bola|boli) (?P<detail>[^.!?;,]+)", re.IGNORECASE)
_HINDI_STATUS = re.compile(r"(?P<status>approve|complete|confirm) hua ya pending hai", re.IGNORECASE)
_HINDI_ACTION = re.compile(r"(?P<time>kal|aaj) (?P<action>[^.!?;,]+?) karna (?:regarding|about) (?P<topic>[^.!?;,]+)", re.IGNORECASE)
_HINDI_SENT = re.compile(r"(?P<item>[^.!?;,]+?) bheja,? (?:but|lekin|par) no (?P<reply>acknowledgement|reply|response)", re.IGNORECASE)
_HINDI_COMPLETED = re.compile(r"(?P<event>[^.!?;,]+?) ho gaya,? (?P<item>[^.!?;,]+?) pending", re.IGNORECASE)
_DEVANAGARI_EVENT = re.compile(
    r"(?P<actor>[^।?!]+?) ने (?P<item>[^।?!]+?) (?P<action>अस्वीकार|स्वीकार|रद्द|पुष्ट|मंज़ूर|मंजूर) कर दिया है।?",
)
_DEVANAGARI_REQUEST = re.compile(
    r"(?P<actor>[^।?!]+?) ने (?P<detail>[^।?!]+? करने) (?:को|के लिए) कहा।?",
)
_HINDI_UNCLEAR_STATUS = re.compile(
    r"(?P<topic>[^.!?;,]+?) ka status (?:clear|saaf|spasht) nahi hai",
    re.IGNORECASE,
)

_CONNECTED_REPORT = re.compile(
    r"(?:got connected|connected|got through) (?:with|to) (?P<contact>[^.!?;,]+?)"
    r"(?:,? and |,? )(?P<speaker>he|she|they) "
    r"(?P<report>told(?: me| us)?(?: that)?|said(?: that)?) (?P<detail>[^.!?;]+)",
    re.IGNORECASE,
)
_WRONG_NUMBER = re.compile(
    r"(?:(?:the |an? )?(?:wrong|incorrect) (?P<label>contact number|phone number|number)"
    r"|(?:the )?(?P<other_label>contact number|phone number|number) (?:is )?(?:wrong|incorrect))"
    r"(?: (?:regarding|for|about) (?P<topic>[^.!?;]+))?",
    re.IGNORECASE,
)
_UNANSWERED_CALL = re.compile(
    r"(?P<writer>I |we )?(?:tried calling|(?:tried|attempted) to (?:call|reach)|called|dialed) "
    r"(?P<contact>[^.!?;]+?)[,;.]? (?:but |however, )?"
    r"(?:there was no (?:response|answer|reply)|no (?:response|answer|reply))"
    r"(?:[,.;]? (?:and )?(?P<disposition>(?:the call|it) (?:went|was sent) to voicemail"
    r"|(?:the )?(?:phone|line) rang out|(?:the )?(?:line|number) was busy|the call disconnected))?",
    re.IGNORECASE,
)
_REALLOCATED = re.compile(
    r"(?P<item>[^.!?;,]+?) (?P<aux>was|were) (?:reallocated|reassigned) to (?P<recipient>me|us|them|him|her|you)",
    re.IGNORECASE,
)
_OUTBOUND_CALLS = re.compile(
    r"(?P<actor>I|we|they|he|she) will make calls (?:regarding|concerning|about|on) (?P<topic>[^.!?;,]+)",
    re.IGNORECASE,
)
_OUTREACH_AFTER_DECLINE = re.compile(
    r"(?P<contact>(?:the )?(?:customer|client|prospect)) (?:is )?not interested (?:in|about) "
    r"(?P<product>[^.!?;,]+?)(?:,| and) (?:they are|they're) already using (?P<system>[^.!?;,]+?),? "
    r"so (?:sent (?:a mail|an email)|dropped (?:a mail|an email)) (?:about|regarding) (?P<topic>[^.!?;,]+)",
    re.IGNORECASE,
)
_INTEREST_WAITING = re.compile(
    r"(?P<contact>(?:the )?(?:customer|client|prospect)) (?:is )?interested (?:in|on) "
    r"(?P<interest>[^.!?;,]+?),? but (?:(?:they are|is) )?(?:waiting for|awaiting) (?P<pending>[^.!?;,]+)",
    re.IGNORECASE,
)
_REPLY_AND_NEXT_ACTION = re.compile(
    r"(?P<activity>[^.!?;]+?),? but no (?P<response>reply|response|acknowledgement)[,;.] "
    r"(?P<writer>I |we )?will (?P<action>call|email|follow up|check back)(?P<detail>\b[^.!?;]*)",
    re.IGNORECASE,
)
_UNKNOWN_ACTOR = re.compile(
    r"(?P<item>[^.!?;,]+?) (?:(?P<tense>was|has been) )?"
    r"(?P<event>disabled|enabled|removed|deleted|changed|paused|reopened|updated|modified)"
    r"(?P<timing> temporarily)?, (?:no one knows|it is unknown) by whom",
    re.IGNORECASE,
)
_REPORTED_QUESTION = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<verb>mentioned|reported|noted|said) (?:that )?(?P<observation>[^.!?;]+?),? "
    r"and asked (?:if|whether) (?P<inquiry>[^.!?;]+)",
    re.IGNORECASE,
)
_ISSUE_AND_REQUEST = re.compile(
    rf"(?P<actor>{_PERSON}) (?P<verb>says|reports|said|reported|mentioned|noted) (?:that )?"
    r"(?P<issue>[^.!?;,]+), (?:and )?(?P<speaker>they|he|she) "
    r"(?P<wants>wants?|would like) (?P<recipient>us|me|you|them) to (?P<action>[^.!?;,]+)",
    re.IGNORECASE,
)
_IMPERSONAL_ACTION = {
    "call": "a call will be made",
    "email": "an email will be sent",
    "follow up": "a follow-up will be made",
    "check back": "a check-in will take place",
}
_OUTREACH_HEADER = re.compile(
    r"(?P<date>\d{1,4}[/.-]\d{1,2}(?:[/.-]\d{2,4})?)\s+[-–—, ]*"
    r"(?P<name>(?-i:[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+){1,2}?)),? "
    r"(?P<title>[^;:]+?)[,;:]?\s+"
    r"(?P<step>\d+(?:st|nd|rd|th))\s+(?P<medium>emailer|e-mail|email|message|outreach) "
    r"(?P<action>has been sent|was sent|sent) (?:regarding|about|concerning|on) (?P<topic>.+)",
    re.IGNORECASE,
)


def _embedded_actor(actor: str) -> str:
    if actor.casefold() == 'i':
        return 'I'
    if actor.casefold() in _POSSESSIVE:
        return actor.lower()
    if re.fullmatch(_ROLE, actor, re.IGNORECASE):
        return 'the IT team' if actor.casefold() == 'it team' else 'the ' + actor.lower()
    return re.sub(r"^(?:The|My|Our|Your|Their) ", lambda match: match[0].lower(), actor)


def _possessive(actor: str) -> str:
    return _POSSESSIVE.get(actor.lower(), f"{_embedded_actor(actor)}'s")


def _present_be(actor: str) -> str:
    return {'i': 'am', 'we': 'are', 'you': 'are', 'they': 'are'}.get(actor.casefold(), 'is')


def _polish_topic(phrase: str) -> str:
    return _BARE_TOPIC.sub(r"\1 the \2", phrase)


def _complete(phrase: str) -> bool:
    return bool(phrase and not _INCOMPLETE_END.search(phrase) and not _CONTINUATION.search(phrase))


def conversational_rewrites(sentence: str) -> list[str]:
    """Render intentions, requests, and live status in the writer's perspective."""
    statement = sentence.removesuffix('.')
    statement = re.sub(r"\b(?:I['’]m|we['’]re|they['’]re|you['’]re)\b",
                       lambda match: _CONTRACTIONS[match[0].casefold().replace('’', "'")], statement, flags=re.IGNORECASE)
    expected = _EXPECTED_COMPLETION.fullmatch(statement)
    if expected:
        item, auxiliary, timing = expected.groups()
        if re.fullmatch(r"(?:the|our|my|their|this|these) (?:[\w-]+ ){0,5}[\w-]+", item, re.IGNORECASE):
            return [f"Completion of {_embedded_actor(item)} is expected {timing}",
                    f"{item} {auxiliary} anticipated to be complete {timing}"]
    no_two = _NO_TWO_ALIKE.fullmatch(statement)
    if no_two:
        group, action = no_two.groups()
        if not re.search(r"\b(?:and|but|or|because|if)\b", action, re.IGNORECASE):
            tense = action.split()[0].lower()
            return [f"No two {group} {action} identically",
                    f"There {tense} no two {group} that {action} in the same way"]
    request = _POLITE_QUESTION.fullmatch(statement) or _POLITE_REQUEST.fullmatch(statement)
    if request and _REQUEST_ACTION.match(request['detail']) and _complete(request['detail']):
        detail = _polish_topic(request['detail'])
        hold = re.fullmatch(r"hold (.+?) until (.+)", detail, re.IGNORECASE)
        if hold:
            item, requirement = hold.groups()
            return [f"Until {requirement}, please hold {item}", f"{item} should be held until {requirement}"]
        return [f"Please {detail}", f"I would like you to {detail}", f"Request: {detail}"]

    question = _NECESSITY_QUESTION.fullmatch(statement)
    if question and _complete(question['detail']):
        actor, detail = _embedded_actor(question['actor']), _polish_topic(question['detail'])
        verb = 'needs' if statement.casefold().startswith('does ') else 'need'
        return [f"Please confirm whether {actor} {verb} to {detail}",
                f"I would like to know whether {actor} {verb} to {detail}"]

    status_question = _STATUS_QUESTION.fullmatch(statement)
    if status_question and _complete(status_question['detail']):
        detail = status_question['detail']
        return [f"Please provide the status of {detail}", f"A status update on {detail} is requested"]

    action = _ACTION.fullmatch(statement)
    if action and _complete(action['detail']):
        actor, modal, detail = action['actor'], action['modal'].lower(), _polish_topic(action['detail'])
        if actor:
            actor = _embedded_actor(actor)
        if detail.lower() == 'follow up' and not actor:
            if modal == 'should':
                return ['A follow-up is recommended', 'Recommended action: follow up']
            return ['A follow-up is needed', 'Action needed: follow up']
        follow_up = _FOLLOW_UP.fullmatch(detail)
        if follow_up:
            # Use the noun spelling while preserving the original topic and timing.
            tail = f"{follow_up['relation'].lower()} {follow_up['topic']}"
            if tail.startswith('about '):
                tail = 'on ' + tail.removeprefix('about ')
            if actor:
                return [f"{actor} {modal} follow up {tail}", f"Following up {tail} is something {actor} {modal} do",
                        f"Action {actor} {modal} take: follow up {tail}"]
            if modal == 'should':
                return [f"A follow-up {tail} is recommended", f"Recommended action: follow up {tail}"]
            return [f"A follow-up {tail} is needed", f"It is necessary to follow up {tail}"]
        if actor:
            return [f"The action {actor} {modal} take is to {detail}", f"Action {actor} {modal} take: {detail}"]
        if modal == 'should':
            return [f"It would be advisable to {detail}", f"Recommended action: {detail}"]
        return [f"It is necessary to {detail}", f"Action needed: {detail}"]

    negative = _NEGATIVE_ACTION.fullmatch(statement)
    if negative and _complete(negative['detail']):
        actor, detail = _embedded_actor(negative['actor']), _polish_topic(negative['detail'])
        person = _OBJECT_PRONOUN.get(actor.casefold(), actor)
        if negative['modal'].lower() in {'cannot', 'can not', "can't"}:
            return [f"{actor} {_present_be(actor)} unable to {detail}",
                    f"It is not possible for {person} to {detail}"]
        return [f"There is no need for {person} to {detail}", f"For {person}, there is no requirement to {detail}"]

    condition = _CONDITION.fullmatch(statement)
    if condition and _complete(condition['detail']):
        actor = _embedded_actor(condition['actor'])
        action = condition['before'] or condition['after']
        detail = condition['detail']
        return [f"Only if {detail} can {actor} {action}", f"{actor} can {action} only on the condition that {detail}"]

    status = _FOLLOW_UP_STATUS.fullmatch(statement)
    if status:
        if statement.casefold().startswith('will '):
            return ['A follow-up will be made', 'Action to be taken: follow up']
        return ['A follow-up is needed', 'Action needed: follow up']

    follow_up = _FOLLOW_UP_INTENT.fullmatch(statement)
    if follow_up and _complete(follow_up['detail']):
        tail = _polish_topic(follow_up['detail'])
        if follow_up['actor']:
            actor = _embedded_actor(follow_up['actor'])
            return [f"{actor} will be following up {tail}", f"Action {actor} will take: follow up {tail}"]
        return [f"A follow-up will take place {tail}", f"Action to be taken: follow up {tail}"]

    follow_up = _FOLLOW_UP_COMMAND.fullmatch(statement)
    if follow_up and _complete(follow_up['detail']):
        tail = _polish_topic(follow_up['detail'])
        return [f"Please follow up {tail}", f"Follow-up action: follow up {tail}"]

    callback = _CALLBACK.fullmatch(statement)
    if callback and _complete(callback['detail']):
        tail = callback['detail']
        return [f"Return the call {tail}", f"Callback action: call back {tail}"]

    conditional = _CONDITIONAL.fullmatch(statement)
    if (conditional and not conditional['action'].lower().startswith(('only ', 'not '))
            and not conditional['action'].lower().endswith(' only')):
        actor, modal, action, requirement = conditional.groups()
        main = f"{_embedded_actor(actor)} {modal} {action}"
        return [f"If {requirement}, {main}", f"{main}, provided that {requirement}"]

    future = _FUTURE_ACTION.fullmatch(statement)
    if future and _complete(future['detail']) and not future['detail'].lower().startswith(('not ', 'only ', 'be ', 'cost ', 'remain ')):
        actor, modal, detail = future['actor'], future['modal'].lower(), _polish_topic(future['detail'])
        if actor:
            actor = _embedded_actor(actor)
            return [f"The action {actor} {modal} take is to {detail}", f"Action {actor} {modal} take: {detail}"]
        if modal == 'will':
            return [f"The action will be to {detail}", f"Action that will be taken: {detail}"]
        return [f"The plan is to {detail}", f"Planned action: {detail}"]

    request = _REQUEST.fullmatch(statement)
    if request and _complete(request['detail']):
        actor, verb, detail = _embedded_actor(request['actor']), request['verb'].lower(), request['detail']
        detail = _polish_topic(detail)
        if detail.lower().startswith('that '):
            return []
        if detail.lower().startswith('to ') and verb in {'want', 'wants', 'would like', 'prefer', 'prefers', 'would prefer'}:
            return [f"What {actor} {verb} to do is {detail[3:]}", f"Action {actor} {verb} to take: {detail[3:]}"]
        if verb in {'prefer', 'prefers', 'would prefer'}:
            return [f"{_possessive(actor)} preference is {detail}", f"What {actor} {verb} is {detail}"]
        if verb in {'need', 'needs'}:
            return [f"What {actor} {verb} is {detail}", f"{_possessive(actor)} requirement is for {detail}"]
        alternate = (f"{_possessive(actor)} search is for {detail}" if verb.endswith('looking for')
                     else f"{actor} {_present_be(actor)} looking for {detail}")
        return [f"What {actor} {verb} is {detail}", alternate]

    reported_request = _REPORTED_REQUEST.fullmatch(statement)
    if reported_request and _complete(reported_request['detail']):
        actor, recipient, detail = reported_request['actor'], reported_request['recipient'], reported_request['detail']
        return [f"{_possessive(actor)} request to {recipient} was to {detail}",
                f"The action {_embedded_actor(actor)} asked {recipient} to take was to {detail}"]

    inquiry = _INQUIRY.fullmatch(statement)
    if inquiry and _complete(inquiry['detail']):
        detail = _polish_topic('about ' + inquiry['detail'])
        if inquiry['actor']:
            actor = _embedded_actor(inquiry['actor'])
            return [f"{actor} raised a question {detail}", f"{_possessive(actor)} question was {detail}"]
        return [f"A question was raised {detail}", f"Question raised {detail}"]

    waiting = _WAITING.fullmatch(statement)
    if waiting and _complete(waiting['detail']):
        actor, auxiliary, detail = waiting['actor'], waiting['aux'], waiting['detail']
        if actor:
            actor = _embedded_actor(actor)
            return [f"{actor} {auxiliary} awaiting {detail}", f"What {actor} {auxiliary} waiting for is {detail}"]
        return [f"Awaiting {detail}", f"Current status: waiting for {detail}"]

    review = _REVIEW.fullmatch(statement)
    if review and _complete(review['detail']):
        actor, detail = _embedded_actor(review['actor']), _polish_topic(review['detail'])
        return [f"{_possessive(actor)} review of {detail} is underway", f"{actor} {review['aux']} conducting a review of {detail}"]

    discussion = _DISCUSSION.fullmatch(statement)
    if discussion and _complete(discussion['detail']):
        actor, contact, detail = discussion['actor'], discussion['contact'], discussion['detail']
        person = f"{actor} " if actor else ''
        if actor:
            return [f"{person}had a conversation with {contact} about {detail}",
                    f"{_possessive(actor)} conversation with {contact} covered {detail}"]
        return [f"Had a conversation with {contact} about {detail}", f"Discussion with {contact}: {detail}"]

    interest = _DECLINED_INTEREST.fullmatch(statement)
    if interest:
        actor, detail = _embedded_actor(interest['actor']), interest['detail']
        tail = f" in {detail}" if detail else ''
        verb = 'have' if actor.lower() in {'i', 'we'} else 'has'
        return [f"{actor} {verb} no interest{tail}", f"{_possessive(actor)} interest{tail or ' level'}: none"]

    readiness = _READINESS.fullmatch(statement)
    if readiness and _complete(readiness['detail']):
        actor, detail = _embedded_actor(readiness['actor']), readiness['detail']
        auxiliary = readiness['aux'] or _present_be(actor)
        return [f"{actor} {auxiliary} not ready to {detail}", f"{_possessive(actor)} readiness to {detail}: not ready",
                f"What {actor} {auxiliary} not ready to do is {detail}"]

    concern = _CONCERN.fullmatch(statement)
    if concern and _complete(concern['detail']):
        actor = _embedded_actor(concern['actor'])
        detail = _polish_topic('about ' + concern['detail'])
        person = _OBJECT_PRONOUN.get(actor.casefold(), actor)
        auxiliary = 'were' if concern['concern'].lower() == 'concerns' else 'was'
        return [f"{concern['concern']} {detail} {auxiliary} {concern['verb']} by {person}",
                f"{actor} brought up {concern['concern']} {detail}"]

    unanswered = _NO_RESPONSE.fullmatch(statement)
    if unanswered:
        actor, contact = unanswered['actor'], unanswered['contact']
        if actor:
            actor = f"{_embedded_actor(actor)} "
        return [f"{actor or ''}reached out{contact} and received no response", f"{_possessive(actor.strip()) + ' ' if actor else ''}outreach{contact} received no response"]

    availability = _REPORTED_AVAILABILITY.fullmatch(statement)
    if availability and _complete(availability['available']) and _complete(availability['condition']):
        speaker, verb, available, pending, auxiliary, condition = availability.groups()
        report = f"{_embedded_actor(speaker)} {verb} that"
        wait = f"{_embedded_actor(pending)} {auxiliary} awaiting {condition}"
        return [f"{report} {available}, whereas {wait}", f"{report} while {available}, {wait}"]

    reported = _REPORTED_STATEMENT.fullmatch(statement)
    if reported and _complete(reported['detail']):
        actor = _embedded_actor(reported['speaker'])
        attributed_to = _OBJECT_PRONOUN.get(actor.casefold(), actor)
        return [f"{actor} stated that {reported['detail']}", f"According to {attributed_to}, {reported['detail']}"]

    contrast = _SHARED_CONTRAST.fullmatch(statement)
    if contrast:
        actor = _embedded_actor(contrast['actor'])
        first, second = contrast['first'], contrast['second']
        next_actor = actor if actor == 'I' else actor[:1].upper() + actor[1:]
        return [f"{actor} {first}. {next_actor} {second}", f"Although {actor} {first}, {actor} {second}"]
    contrast = _CONTRAST.fullmatch(statement)
    if contrast and _ATTRIBUTED_OUTCOME.fullmatch(contrast['first']):
        latter = _ATTRIBUTED_OUTCOME.fullmatch(contrast['second'])
        if latter:
            second = f"{_embedded_actor(latter['actor'])} {latter['outcome']}"
            return [f"{contrast['first']}. However, {second}", f"{contrast['first']}, whereas {second}"]

    conditional = _UNLESS.fullmatch(statement)
    if conditional:
        actor = _embedded_actor(conditional['actor'])
        action, requirement = conditional['action'], conditional['condition']
        return [f"Unless {requirement}, {actor} will not {action}", f"{actor} will {action} only if {requirement}"]

    decision = _DECISION.fullmatch(statement)
    if decision:
        actor, goal = _embedded_actor(decision['actor']), decision['goal']
        return [f"{actor} {decision['verb']} aiming for {goal}", f"{_possessive(actor)} goal is {goal}"]

    excluded = _KEEP_EXCLUDED.fullmatch(statement)
    if excluded:
        item, requirement = excluded['item'], excluded['condition']
        return [f"Until {requirement}, keep {item} excluded", f"Continue to exclude {item} until {requirement}"]

    outcome = _TIMED_OUTCOME.fullmatch(statement)
    if outcome:
        event, result, timing = outcome['event'], outcome['outcome'], outcome['time']
        return [f"{timing}, {_embedded_actor(event)} ended {result}", f"{event} concluded {result} {timing}"]

    liked = _LIKED_WITH_ISSUE.fullmatch(statement)
    if liked:
        actor, item, topic = liked.groups()
        actor = _embedded_actor(actor)
        item = f"the {item}" if item.lower() in {"demo", "call", "workshop", "walkthrough"} else item
        return [f"{actor} liked {item}, but there was a {topic} issue",
                f"There was a {topic} issue, although {actor} liked {item}"]
    return []


def hindi_rewrites(text: str) -> list[str]:
    """Copyedit common Hindi and code-switched structures without translating them."""
    source = text.rstrip('.')
    native = _DEVANAGARI_EVENT.fullmatch(source)
    if native:
        actor, item, action = native.groups()
        item = item.removesuffix(' को')
        return [f"{actor} ने {item} को {action} किया है।", f"{item} को {actor} ने {action} कर दिया है।"]
    native_request = _DEVANAGARI_REQUEST.fullmatch(source)
    if native_request:
        actor, detail = native_request.groups()
        return [f"{actor} ने {detail} का अनुरोध किया।", f"{detail} के लिए {actor} ने कहा।"]

    unclear = _HINDI_UNCLEAR_STATUS.fullmatch(source)
    if unclear:
        topic = unclear["topic"]
        return [f"Yeh clear nahi hai ki {topic} ka status kya hai",
                f"{topic} ka status spasht nahi hai", f"{topic} ki sthiti clear nahi hai"]

    contrast = _HINDI_CONTRAST.fullmatch(source)
    if contrast:
        first, second = contrast.groups()
        return [f"{first}, lekin {second}", f"{second}, halanki {first}"]

    reported = _HINDI_REPORTED.fullmatch(source)
    if reported:
        actor, detail = reported.groups()
        return [f"{actor} ne kaha ki {detail}", f"{actor} ke mutabik, {detail}"]

    action = _HINDI_ACTION.fullmatch(source)
    if action:
        timing, task, topic = action.groups()
        return [f"{topic} ke baare mein {timing} {task} karna hai", f"{timing} {topic} ke sambandh mein {task} karna hai"]

    status = _HINDI_STATUS.fullmatch(source)
    if status:
        verb = status['status']
        return [f"Status clear nahi hai: {verb} hua hai ya pending hai",
                f"Yeh pata nahi hai ki {verb} hua hai ya abhi pending hai"]

    sent = _HINDI_SENT.fullmatch(source)
    if sent:
        item, reply = sent.groups()
        return [f"{item} bheja gaya, lekin koi {reply} nahi mila", f"Koi {reply} nahi mila, halanki {item} bheja gaya"]

    completed = _HINDI_COMPLETED.fullmatch(source)
    if completed:
        event, item = completed.groups()
        return [f"{event} poora ho gaya hai, aur {item} pending hai", f"{item} abhi pending hai. {event} ho gaya hai"]
    return []


def outreach_rewrites(sentence: str) -> list[str]:
    """Rephrase common outreach notes while retaining contact and outcome details."""
    text = sentence.removesuffix(".")
    interest = _INTEREST_WAITING.fullmatch(text)
    if interest and _complete(interest["interest"]) and _complete(interest["pending"]):
        contact, topic, pending = interest.groups()
        contact = _embedded_actor(contact)
        if topic.casefold() in {"project", "proposal", "product"}:
            topic = f"the {topic}"
        if re.fullmatch(r"(?:budget|pricing|commercial) discussion", pending, re.IGNORECASE):
            pending = f"a {pending}"
        detail = f"{contact} is interested in {topic}"
        return [f"{detail}, but they are waiting for {pending}",
                f"While {detail}, they are awaiting {pending}"]

    decline = _OUTREACH_AFTER_DECLINE.fullmatch(text)
    if decline:
        contact, product, system, topic = decline.groups()
        contact = _embedded_actor(contact)
        detail = f"{contact} is not interested in {product} and already uses {system}"
        email = f"an email about {topic} was sent"
        return [f"{detail}, so {email}", f"Because {detail}, {email}"]
    report = _CONNECTED_REPORT.fullmatch(text)
    if report:
        contact, speaker, verb, detail = report.groups()
        if contact.lower().startswith(("director of ", "head of ")):
            contact = f"the {contact}"
        detail = re.sub(r"\band told to remove (.+?) from (.+)$", r"and requested that \1 be removed from \2",
                        detail, flags=re.IGNORECASE)
        verb = verb.lower().removesuffix(" that")
        if verb == "told":
            verb = "said"
        return [f"Connected with {contact}. {speaker.capitalize()} {verb} that {detail}",
                f"Made contact with {contact}, and {speaker} {verb} that {detail}"]

    wrong_number = _WRONG_NUMBER.fullmatch(text)
    if wrong_number:
        label = (wrong_number["label"] or wrong_number["other_label"]).lower()
        topic = wrong_number["topic"]
        if topic:
            return [f"The {label} for {topic} is incorrect", f"For {topic}, the {label} is incorrect"]
        return [f"The {label} is incorrect", f"This is the wrong {label}"]

    call = _UNANSWERED_CALL.fullmatch(text)
    if call:
        actor = call["writer"] or ""
        contact = call["contact"]
        outcome = call["disposition"] or ""
        outcome = re.sub(r"^it\b", "the call", outcome, flags=re.IGNORECASE)
        end = f". {outcome[0].upper()}{outcome[1:]}" if outcome else ""
        possessive = {"i": "My", "we": "Our"}.get(actor.strip().casefold(), "The")
        return [f"{actor}tried to call {contact}, but there was no answer{end}",
                f"{possessive} call to {contact} went unanswered{end}"]

    allocation = _REALLOCATED.fullmatch(text)
    if allocation and not re.search(r"\b(?:and|but|that|because|if)\b", allocation["item"], re.IGNORECASE):
        item, original_aux, recipient = allocation.groups()
        return [f"{item} {original_aux} reassigned to {recipient}",
                f"The reallocation assigned {_embedded_actor(item)} to {recipient}"]

    outbound = _OUTBOUND_CALLS.fullmatch(text)
    if outbound:
        actor, topic = outbound.groups()
        return [f"{_embedded_actor(actor)} will make calls about {topic}",
                f"{_embedded_actor(actor)} will be calling about {topic}"]

    follow_up = _REPLY_AND_NEXT_ACTION.fullmatch(text)
    if follow_up:
        activity, response, writer, action, detail = follow_up.groups()
        planned = f"{writer}will {action}" if writer else _IMPERSONAL_ACTION[action.lower()]
        if detail.lower().startswith((" to ", " with ", " after ", " before ", " on ", " at ", " about ", " regarding ")):
            planned += detail
        elif detail:
            planned = f"{writer or ''}will {action}{detail}"
        planned = planned[:1].upper() + planned[1:]
        return [f"{activity}. There was no {response}. {planned}",
                f"{activity}, with no {response}. {planned}"]

    unknown_actor = _UNKNOWN_ACTOR.fullmatch(text)
    if unknown_actor:
        item, tense, event, timing = unknown_actor.groups()
        timing = timing or ""
        return [f"{item} {tense or 'was'} {event}{timing}. Who took the action is unknown",
                f"It is unclear who {event} {_embedded_actor(item)}{timing}"]

    reported_question = _REPORTED_QUESTION.fullmatch(text)
    if reported_question:
        actor, verb, observation, inquiry = reported_question.groups()
        actor = _embedded_actor(actor)
        subject = actor[:1].upper() + actor[1:]
        return [f"{subject} {verb} that {observation}. {subject} asked whether {inquiry}",
                f"{_possessive(actor)} question was whether {inquiry}. {subject} also {verb} that {observation}"]

    issue_request = _ISSUE_AND_REQUEST.fullmatch(text)
    if issue_request:
        actor, verb, issue, speaker, wants, recipient, action = issue_request.groups()
        action = re.sub(r" please$", "", action, flags=re.IGNORECASE)
        report = f"{actor} {verb} that {issue}"
        return [f"{report}. {speaker.capitalize()} {wants} {recipient} to {action}",
                f"{report}. What {speaker} {wants} is for {recipient} to {action}"]

    log = _OUTREACH_HEADER.fullmatch(text)
    if log:
        date, name, title, step, medium, action, topic = log.groups()
        title = " ".join(word if word.isupper() else word.capitalize() for word in title.split())
        contact = f"{name}, {title}"
        action = "was sent" if action.lower() == "sent" else action.lower()
        return [f"{date} — {contact}. The {step} {medium} about {topic} {action}",
                f"{contact} ({date}). The {step} {medium} {action} concerning {topic}"]
    return []
