import logging
from typing import Any

from gns_api.atom import Atom

from alert.utils.structures import EventToDict
from utils.structure import EmailParamsDict, ListStr

logger = logging.getLogger(__name__)


class AtomHandler:
    atom = Atom()

    @classmethod
    def _get_message(cls, email_type: str, **kwargs: Any) -> str:
        message = cls.atom.get_message(email_type, **kwargs)
        return message

    @classmethod
    def _generate_event_table_content(cls, event_list: list[EventToDict]) -> str:
        event_info_template_list = [
            """
            <tr>
              <th>Hostname</th>
              <th>Interface</th>
              <th>Brief</th>
              <th>Message</th>
              <th>Event ID</th>
            </tr>
            """,
        ]
        for event in event_list:
            event_info_template_list.append(
                f"""
            <tr>
              <td>{event["hostname"]}</td>
              <td>{event["interface"]}</td>
              <td>{event["brief"]}</td>
              <td>{event["message"]}</td>
              <td>{event["id"]}</td>
            </tr>
            """
            )
        event_table_content = "".join(event_info_template_list)
        return event_table_content

    @classmethod
    def _get_email_params(cls, cr_number: str, event_list: list[EventToDict]) -> EmailParamsDict:
        event_table_content = cls._generate_event_table_content(event_list)
        return {"cr_number": cr_number, "event_table_content": event_table_content}

    @classmethod
    def _send_email(cls, email_receivers: ListStr, message: str, subject_content: str, email_bcc: ListStr) -> None:
        cls.atom.send_email_by_atom(email_receivers, message, subject_content, email_bcc)

    @classmethod
    def send_email(
        cls,
        email_type: str,
        cr_number: str,
        event_list: list[EventToDict],
        email_receivers: ListStr,
        email_bcc: ListStr,
        subject_content: str,
    ) -> None:
        kwargs = cls._get_email_params(cr_number, event_list)
        email_message = cls._get_message(email_type=email_type, **kwargs)
        cls._send_email(
            email_receivers=email_receivers,
            message=email_message,
            subject_content=subject_content,
            email_bcc=email_bcc,
        )
