"""Stage 4a - Pronunciation: rewrite technical tokens so TTS says them right.

Only the audio uses this; captions keep the original spelling.
Extend PRONUNCIATIONS (or pass a custom dict) for product names.
"""

from __future__ import annotations

import re

PRONUNCIATIONS: dict[str, str] = {
    "kubectl": "cube control",
    "k8s": "kubernetes",
    "nginx": "engine x",
    "postgresql": "postgres Q L",
    "mysql": "my sequel",
    "sql": "sequel",
    "nosql": "no sequel",
    "json": "jason",
    "yaml": "yamel",
    "gRPC": "G R P C",
    "grpc": "G R P C",
    "api": "A P I",
    "apis": "A P Is",
    "cli": "C L I",
    "ui": "U I",
    "url": "U R L",
    "http": "H T T P",
    "https": "H T T P S",
    "tcp": "T C P",
    "udp": "U D P",
    "dns": "D N S",
    "cpu": "C P U",
    "gpu": "G P U",
    "llm": "L L M",
    "llms": "L L Ms",
    "rpc": "R P C",
    "jwt": "J W T",
    "oauth": "oh auth",
    "cdn": "C D N",
    "s3": "S 3",
    "scip": "skip",
    "parquet": "par kay",
    "ci": "C I",
    "ml": "M L",
    "abfs": "A B F S",
    "gke": "G K E",
    "diloco": "dye low co",
    "lru": "L R U",
    "proxysql": "proxy sequel",
    "waituntil": "wait until",
    "castle": "castle",
    "kl": "K L",
    "sms": "S M S",
    "chronon": "crow non",
    "emte": "E M T E",
    "mte": "M T E",
    "mie": "M I E",
    "pq3": "P Q three",
    "kyber": "kye ber",
    "pcc": "P C C",
    "ohttp": "O H T T P",
    "kalloc": "kay alloc",
    "xnu": "X N U",
    "iovec": "eye oh vec",
    "timespec": "time spec",
    "truetype": "true type",
    "noncopyable": "non copyable",
    "ec2": "E C 2",
    "redis": "reddis",
    "regex": "rej ex",
    "async": "a sink",
    "stdin": "standard in",
    "stdout": "standard out",
    "sudo": "sue doo",
    "lru": "L R U",
    "p99": "P 99",
    "ms": "milliseconds",
    "eta": "E T A",
    "etas": "E T As",
    "mtls": "M T L S",
    "oauth2": "oh auth two",
    "dlq": "D L Q",
    "vm": "V M",
    "vms": "V Ms",
    "microvm": "micro V M",
    "microvms": "micro V Ms",
    "gvisor": "G visor",
    "io": "I O",
    "iops": "I ops",
    "jvm": "J V M",
    "numa": "noo-mah",
    "merkle": "merkel",
    "bitly": "bit lee",
    "ipfs": "I P F S",
    "zfs": "Z F S",
    "couchdb": "couch D B",
    "mongodb": "mongo D B",
    "fidge": "fij",
    "resync": "ree sink",
    "dynamo": "dye nuh mo",
    "paxos": "pack sohss",
    "md5": "M D five",
    "mapreduce": "map reduce",
    "mvcc": "M V C C",
    "lsm": "L S M",
    "idempotent": "eye dem potent",
    "idempotence": "eye dem potence",
    "geohash": "jee oh hash",
    "hyperloglog": "hyper log log",
    "simd": "sim dee",
    "oltp": "O L T P",
    "olap": "oh lap",
    "bigquery": "big query",
    "fifo": "fye foh",
    "lfu": "L F U",
    "belady": "bel uh dee",
    "cdns": "C D Ns",
    "ntp": "N T P",
    "pbft": "P B F T",
    "shostak": "shoss tak",
    "chandy": "chan dee",
    "etcd": "et see dee",
    "gfs": "G F S",
    "bigtable": "big table",
    "xor": "ex or",
    "hdfs": "H D F S",
    "crc": "C R C",
    "sata": "say tuh",
    "gzip": "gee zip",
    "rpo": "R P O",
    "rto": "R T O",
    "trie": "try",
    "tries": "tries",
    "wss": "W S S",
    "abr": "A B R",
    "tls": "T L S",
    "html5": "H T M L five",
    "onmessage": "on message",
    "codd": "cod",
    "crdt": "C R D T",
    "crdts": "C R D Ts",
    "riak": "ree ack",
    "bson": "bee son",
    "truetime": "true time",
    "cqrs": "C Q R S",
    "heroku": "heh roh koo",
}

_BIG_O = re.compile(r"\bO\(([^)]+)\)")


def _speak_big_o(m: re.Match) -> str:
    inner = m.group(1).replace("log n", "log en").replace("n^2", "n squared").replace("n²", "n squared")
    inner = inner.replace("*", " times ").replace("1", "one")
    return f"O of {inner}"


def speakable(text: str, extra: dict[str, str] | None = None) -> str:
    table = {k.lower(): v for k, v in PRONUNCIATIONS.items()}
    if extra:
        table.update({k.lower(): v for k, v in extra.items()})
    text = _BIG_O.sub(_speak_big_o, text)
    text = text.replace("->", " to ").replace("→", " to ").replace("~", "about ")

    def repl(m: re.Match) -> str:
        word = m.group(0)
        return table.get(word.lower(), word)

    return re.sub(r"[A-Za-z][A-Za-z0-9]*", repl, text)
