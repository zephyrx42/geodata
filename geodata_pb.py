"""Xray DAT 的 protobuf 线格式。消息上未知的字段由 protobuf 保留。"""
from __future__ import annotations

from google.protobuf import descriptor_pb2 as pb
from google.protobuf import descriptor_pool, message_factory

TYPE_TO_NAME = {0: "keyword", 1: "regexp", 2: "domain", 3: "full"}
NAME_TO_TYPE = {name: number for number, name in TYPE_TO_NAME.items()}
NAME_TO_TYPE["plain"] = NAME_TO_TYPE["keyword"]


def _schema() -> descriptor_pool.DescriptorPool:
    schema = pb.FileDescriptorProto(name="geodata.proto", package="router", syntax="proto3")
    kind = pb.FieldDescriptorProto

    def field(message: pb.DescriptorProto, name: str, number: int, field_type: int,
              *, ref: str = "", repeated: bool = False, oneof: bool = False) -> None:
        item = message.field.add(name=name, number=number, type=field_type)
        item.label = kind.LABEL_REPEATED if repeated else kind.LABEL_OPTIONAL
        if ref:
            item.type_name = ".router." + ref
        if oneof:
            item.oneof_index = 0

    domain = schema.message_type.add(name="Domain")
    domain_type = domain.enum_type.add(name="Type")
    for number, name in enumerate(("Plain", "Regex", "Domain", "Full")):
        domain_type.value.add(name=name, number=number)
    attr = domain.nested_type.add(name="Attribute")
    attr.oneof_decl.add(name="typed_value")
    field(attr, "key", 1, kind.TYPE_STRING)
    field(attr, "bool_value", 2, kind.TYPE_BOOL, oneof=True)
    field(attr, "int_value", 3, kind.TYPE_INT64, oneof=True)
    field(domain, "type", 1, kind.TYPE_ENUM, ref="Domain.Type")
    field(domain, "value", 2, kind.TYPE_STRING)
    field(domain, "attribute", 3, kind.TYPE_MESSAGE, ref="Domain.Attribute", repeated=True)

    cidr = schema.message_type.add(name="CIDR")
    field(cidr, "ip", 1, kind.TYPE_BYTES)
    field(cidr, "prefix", 2, kind.TYPE_UINT32)
    for name, entry, ref in (("GeoSite", "domain", "Domain"), ("GeoIP", "cidr", "CIDR")):
        message = schema.message_type.add(name=name)
        field(message, "country_code", 1, kind.TYPE_STRING)
        field(message, entry, 2, kind.TYPE_MESSAGE, ref=ref, repeated=True)
        if name == "GeoIP":
            field(message, "reverse_match", 3, kind.TYPE_BOOL)
        messages = schema.message_type.add(name=name + "List")
        field(messages, "entry", 1, kind.TYPE_MESSAGE, ref=name, repeated=True)

    pool = descriptor_pool.DescriptorPool()
    pool.Add(schema)
    return pool


_POOL = _schema()
GeoSiteList = message_factory.GetMessageClass(_POOL.FindMessageTypeByName("router.GeoSiteList"))
GeoIPList = message_factory.GetMessageClass(_POOL.FindMessageTypeByName("router.GeoIPList"))
