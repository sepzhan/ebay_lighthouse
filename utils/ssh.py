from __future__ import annotations

import logging
from typing import Literal

from paramiko import AutoAddPolicy, SSHClient
from paramiko.ssh_exception import AuthenticationException

logger = logging.getLogger(__name__)


class RemoteClient:
    """Client to interact with a remote host via SSH & SCP."""

    def __init__(self, host: str, user: str, password: str, ssh_key_filepath: str | None = None):
        self.host = host
        self.user = user
        self.password = password
        self.ssh_key_filepath = ssh_key_filepath
        self.client: SSHClient | None = None

    def connect(self) -> None:
        """Open connection to remote host."""
        if self.client is not None:
            return
        try:
            _client = SSHClient()
            _client.load_system_host_keys()
            _client.set_missing_host_key_policy(AutoAddPolicy())
            _client.connect(
                self.host,
                username=self.user,
                password=self.password,
                key_filename=self.ssh_key_filepath,
                timeout=5000,
            )
            self.client = _client
        except AuthenticationException as exc:
            import traceback

            logger.error(f"host: {self.host}, user: {self.user}, password: {self.password}")
            logger.error(f"Authentication failed, {traceback.format_exc()}")
            raise exc

    def disconnect(self) -> None:
        if self.client:
            self.client.close()

    def execute_commands(self, commands: list[str]) -> None:
        """
        Execute multiple commands in succession.

        :param commands: List of unix commands as strings.
        :type commands: List[str]
        """
        for cmd in commands:
            assert self.client is not None
            _, stdout, _ = self.client.exec_command(cmd)
            stdout.channel.recv_exit_status()
            response = stdout.readlines()
            for line in response:
                logger.info(f"SSH to {self.host} —— INPUT: {cmd} | OUTPUT: {line}")

    def __enter__(self: RemoteClient) -> RemoteClient:
        self.connect()
        logger.info(f"connected to {self.host}")
        return self

    def __exit__(self, exc_type: str, exc_val: str, exc_tb: str) -> Literal[False]:
        self.disconnect()
        return False
