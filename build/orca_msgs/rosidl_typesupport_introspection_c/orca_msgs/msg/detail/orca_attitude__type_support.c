// generated from rosidl_typesupport_introspection_c/resource/idl__type_support.c.em
// with input from orca_msgs:msg/OrcaAttitude.idl
// generated code does not contain a copyright notice

#include <stddef.h>
#include "orca_msgs/msg/detail/orca_attitude__rosidl_typesupport_introspection_c.h"
#include "orca_msgs/msg/rosidl_typesupport_introspection_c__visibility_control.h"
#include "rosidl_typesupport_introspection_c/field_types.h"
#include "rosidl_typesupport_introspection_c/identifier.h"
#include "rosidl_typesupport_introspection_c/message_introspection.h"
#include "orca_msgs/msg/detail/orca_attitude__functions.h"
#include "orca_msgs/msg/detail/orca_attitude__struct.h"


#ifdef __cplusplus
extern "C"
{
#endif

void orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_init_function(
  void * message_memory, enum rosidl_runtime_c__message_initialization _init)
{
  // TODO(karsten1987): initializers are not yet implemented for typesupport c
  // see https://github.com/ros2/ros2/issues/397
  (void) _init;
  orca_msgs__msg__OrcaAttitude__init(message_memory);
}

void orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_fini_function(void * message_memory)
{
  orca_msgs__msg__OrcaAttitude__fini(message_memory);
}

static rosidl_typesupport_introspection_c__MessageMember orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_member_array[7] = {
  {
    "roll_deg",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, roll_deg),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "pitch_deg",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, pitch_deg),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "yaw_deg",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, yaw_deg),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "initial_deg",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, initial_deg),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "rollspeed_deg_s",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, rollspeed_deg_s),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "pitchspeed_deg_s",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, pitchspeed_deg_s),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "yawspeed_deg_s",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(orca_msgs__msg__OrcaAttitude, yawspeed_deg_s),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  }
};

static const rosidl_typesupport_introspection_c__MessageMembers orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_members = {
  "orca_msgs__msg",  // message namespace
  "OrcaAttitude",  // message name
  7,  // number of fields
  sizeof(orca_msgs__msg__OrcaAttitude),
  orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_member_array,  // message members
  orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_init_function,  // function to initialize message memory (memory has to be allocated)
  orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_fini_function  // function to terminate message instance (will not free memory)
};

// this is not const since it must be initialized on first access
// since C does not allow non-integral compile-time constants
static rosidl_message_type_support_t orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_type_support_handle = {
  0,
  &orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_members,
  get_message_typesupport_handle_function,
};

ROSIDL_TYPESUPPORT_INTROSPECTION_C_EXPORT_orca_msgs
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, orca_msgs, msg, OrcaAttitude)() {
  if (!orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_type_support_handle.typesupport_identifier) {
    orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_type_support_handle.typesupport_identifier =
      rosidl_typesupport_introspection_c__identifier;
  }
  return &orca_msgs__msg__OrcaAttitude__rosidl_typesupport_introspection_c__OrcaAttitude_message_type_support_handle;
}
#ifdef __cplusplus
}
#endif
