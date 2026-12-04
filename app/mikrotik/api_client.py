import hashlib
import socket
import ssl
import time
from dataclasses import dataclass


@dataclass
class PingResult:
    ip: str
    reachable: bool
    rtt_ms: float | None = None
    raw_status: str = ""


class MikroTikApiError(Exception):
    """Raised when connecting to or querying the RouterOS API fails."""


class MikroTikApiClient:
    """
    MikroTik RouterOS API client supporting:
      - Sample/mock mode (for testing without a physical MikroTik router)
      - Live RouterOS API (port 8728 plain or port 8729 SSL)
      - One-shot ping_target() and continuous live streaming listen_ping()
    """

    def __init__(
        self,
        host: str,
        port: int = 8728,
        username: str = "admin",
        password: str = "",
        use_ssl: bool = False,
        timeout: float = 5.0,
        mock_mode: bool = False,
        mock_simulate_timeout: bool = False,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_ssl = use_ssl or (port == 8729)
        self.timeout = timeout
        self.mock_mode = mock_mode
        self.mock_simulate_timeout = mock_simulate_timeout
        self._sock: socket.socket | None = None

    # ------------------------------------------------------------------
    # RouterOS API Wire Protocol Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _encode_length(length: int) -> bytes:
        if length < 0x80:
            return bytes([length])
        if length < 0x4000:
            length |= 0x8000
            return length.to_bytes(2, "big")
        if length < 0x200000:
            length |= 0xC00000
            return length.to_bytes(3, "big")
        if length < 0x10000000:
            length |= 0xE0000000
            return length.to_bytes(4, "big")
        return b"\xF0" + length.to_bytes(4, "big")

    def _read_exact(self, n: int) -> bytes:
        assert self._sock is not None
        chunks = bytearray()
        while len(chunks) < n:
            part = self._sock.recv(n - len(chunks))
            if not part:
                raise MikroTikApiError("Connection closed unexpectedly by MikroTik API.")
            chunks.extend(part)
        return bytes(chunks)

    def _read_length(self) -> int:
        first = self._read_exact(1)[0]
        if (first & 0x80) == 0x00:
            return first
        if (first & 0xC0) == 0x80:
            second = self._read_exact(1)[0]
            return ((first & ~0xC0) << 8) + second
        if (first & 0xE0) == 0xC0:
            rest = self._read_exact(2)
            return ((first & ~0xE0) << 16) + int.from_bytes(rest, "big")
        if (first & 0xF0) == 0xE0:
            rest = self._read_exact(3)
            return ((first & ~0xF0) << 24) + int.from_bytes(rest, "big")
        if first == 0xF0:
            rest = self._read_exact(4)
            return int.from_bytes(rest, "big")
        raise MikroTikApiError(f"Invalid RouterOS API length prefix: {first:#x}")

    def _write_word(self, word: str):
        assert self._sock is not None
        encoded = word.encode("utf-8")
        self._sock.sendall(self._encode_length(len(encoded)) + encoded)

    def _read_word(self) -> str:
        length = self._read_length()
        if length == 0:
            return ""
        return self._read_exact(length).decode("utf-8", errors="replace")

    def send_sentence(self, words: list[str]) -> list[dict[str, str]]:
        if self._sock is None:
            raise MikroTikApiError("Not connected to MikroTik API.")

        for word in words:
            self._write_word(word)
        self._write_word("")

        replies: list[dict[str, str]] = []
        current: dict[str, str] = {}

        while True:
            word = self._read_word()
            if word == "":
                if current:
                    replies.append(current)
                    current = {}
                continue

            if word == "!done":
                if current:
                    replies.append(current)
                return replies

            if word == "!trap" or word == "!fatal":
                current["_reply"] = word
                replies.append(current)
                raise MikroTikApiError(f"RouterOS API error ({word}): {current}")

            if word.startswith("!"):
                if current:
                    replies.append(current)
                current = {"_reply": word}
            elif word.startswith("="):
                key_val = word[1:]
                if "=" in key_val:
                    k, v = key_val.split("=", 1)
                    current[k] = v

    # ------------------------------------------------------------------
    # Connection & Login
    # ------------------------------------------------------------------
    def connect(self):
        if self.mock_mode:
            return

        raw_sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        raw_sock.settimeout(self.timeout)

        if self.use_ssl:
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            self._sock = context.wrap_socket(raw_sock, server_hostname=self.host)
        else:
            self._sock = raw_sock

        login_resp = self.send_sentence(
            ["/login", f"=name={self.username}", f"=password={self.password}"]
        )

        # Older RouterOS (<6.43) challenge-response flow if 'ret' is returned
        challenge_hex = None
        for row in login_resp:
            if "ret" in row:
                challenge_hex = row["ret"]
                break

        if challenge_hex:
            md5 = hashlib.md5()
            md5.update(b"\x00")
            md5.update(self.password.encode("utf-8"))
            md5.update(bytes.fromhex(challenge_hex))
            self.send_sentence(
                [
                    "/login",
                    f"=name={self.username}",
                    f"=response=00{md5.hexdigest()}",
                ]
            )

    def close(self):
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    # ------------------------------------------------------------------
    # Ping Execution (One-Shot & Live Stream)
    # ------------------------------------------------------------------
    def ping_target(self, target_ip: str, count: int = 1) -> PingResult:
        if self.mock_mode:
            if self.mock_simulate_timeout:
                return PingResult(
                    ip=target_ip,
                    reachable=False,
                    rtt_ms=None,
                    raw_status="mock_timeout",
                )
            return PingResult(
                ip=target_ip,
                reachable=True,
                rtt_ms=12.4,
                raw_status="mock_reply",
            )

        rows = self.send_sentence(
            [
                "/ping",
                f"=address={target_ip}",
                f"=count={count}",
            ]
        )

        best_rtt: float | None = None
        any_reply = False
        explicit_failure_status: str | None = None

        for row in rows:
            status = row.get("status", "").strip().lower()
            time_str = row.get("time") or row.get("avg-rtt")
            received_str = row.get("received")
            loss_str = row.get("packet-loss")

            if time_str:
                any_reply = True
                cleaned = time_str.replace("ms", "").strip()
                try:
                    rtt_val = float(cleaned)
                    if best_rtt is None or rtt_val < best_rtt:
                        best_rtt = rtt_val
                except ValueError:
                    pass

            if received_str is not None:
                try:
                    if int(received_str) > 0:
                        any_reply = True
                except ValueError:
                    pass

            if loss_str is not None:
                cleaned_loss = loss_str.replace("%", "").strip()
                try:
                    if float(cleaned_loss) < 100.0:
                        any_reply = True
                except ValueError:
                    pass

            if status in {
                "timeout",
                "host unreachable",
                "net unreachable",
                "no route to host",
                "packet rejected",
            } or any(
                token in status
                for token in ("timeout", "unreachable", "rejected", "no route")
            ):
                explicit_failure_status = status

        if any_reply and not explicit_failure_status:
            return PingResult(
                ip=target_ip,
                reachable=True,
                rtt_ms=best_rtt,
                raw_status="ok",
            )

        return PingResult(
            ip=target_ip,
            reachable=False,
            rtt_ms=None,
            raw_status=explicit_failure_status or (f"no_reply:{rows}" if rows else "empty_reply"),
        )

    def listen_ping(
        self,
        target_ip: str,
        interval_sec: float = 1.0,
        stop_check=None,
        max_idle_timeouts: int = 3,
    ):
        """
        Streams live /ping sentences from RouterOS API continuously.
        Automatically re-starts /ping if the router stream ends or stalls.
        """
        if self.mock_mode:
            while stop_check is None or not stop_check():
                if self.mock_simulate_timeout:
                    yield PingResult(
                        ip=target_ip,
                        reachable=False,
                        rtt_ms=None,
                        raw_status="mock_timeout",
                    )
                else:
                    yield PingResult(
                        ip=target_ip,
                        reachable=True,
                        rtt_ms=12.4,
                        raw_status="mock_reply",
                    )
                time.sleep(interval_sec)
            return

        if self._sock is None:
            raise MikroTikApiError("Not connected to MikroTik API.")

        previous_timeout = self._sock.gettimeout()
        self._sock.settimeout(max(1.5, interval_sec + 1.0))

        try:
            while stop_check is None or not stop_check():
                for word in [
                    "/ping",
                    f"=address={target_ip}",
                    f"=interval={interval_sec:g}s",
                ]:
                    self._write_word(word)
                self._write_word("")

                current: dict[str, str] = {}
                idle_timeouts = 0
                stream_ended = False

                while stop_check is None or not stop_check():
                    try:
                        word = self._read_word()
                        idle_timeouts = 0
                    except socket.timeout:
                        idle_timeouts += 1
                        if idle_timeouts >= max_idle_timeouts:
                            break
                        continue

                    if word == "":
                        if current:
                            reply_type = current.get("_reply", "")
                            if reply_type in ("!trap", "!fatal"):
                                raise MikroTikApiError(
                                    f"RouterOS ping stream error: {current}"
                                )
                            if reply_type == "!done":
                                stream_ended = True
                                break

                            status = current.get("status", "").strip().lower()
                            time_str = current.get("time") or current.get("avg-rtt")
                            received_str = current.get("received")

                            is_failure = (
                                status
                                in {
                                    "timeout",
                                    "host unreachable",
                                    "net unreachable",
                                    "no route to host",
                                    "packet rejected",
                                }
                                or any(
                                    token in status
                                    for token in (
                                        "timeout",
                                        "unreachable",
                                        "rejected",
                                        "no route",
                                    )
                                )
                            )

                            rtt_val: float | None = None
                            if time_str:
                                try:
                                    rtt_val = float(time_str.replace("ms", "").strip())
                                except ValueError:
                                    rtt_val = None

                            has_reply = (
                                not is_failure
                                and (
                                    rtt_val is not None
                                    or bool(time_str)
                                    or (
                                        received_str is not None
                                        and received_str.isdigit()
                                        and int(received_str) > 0
                                    )
                                )
                            )

                            if has_reply:
                                yield PingResult(
                                    ip=target_ip,
                                    reachable=True,
                                    rtt_ms=rtt_val,
                                    raw_status=status or "ok",
                                )
                            else:
                                yield PingResult(
                                    ip=target_ip,
                                    reachable=False,
                                    rtt_ms=None,
                                    raw_status=status
                                    or f"timeout_or_no_reply:{current}",
                                )
                            current = {}
                        continue

                    if word.startswith("!"):
                        current = {"_reply": word}
                    elif word.startswith("="):
                        key_val = word[1:]
                        if "=" in key_val:
                            k, v = key_val.split("=", 1)
                            current[k] = v

                if stop_check is not None and stop_check():
                    break

                if not stream_ended:
                    try:
                        self._sock.settimeout(1.5)
                        self._write_word("/cancel")
                        self._write_word("")
                    except Exception:
                        pass
                    finally:
                        self._sock.settimeout(max(1.5, interval_sec + 1.0))
        finally:
            if self._sock is not None:
                try:
                    self._sock.settimeout(2.0)
                    self._write_word("/cancel")
                    self._write_word("")
                except Exception:
                    pass
                try:
                    self._sock.settimeout(previous_timeout)
                except Exception:
                    pass