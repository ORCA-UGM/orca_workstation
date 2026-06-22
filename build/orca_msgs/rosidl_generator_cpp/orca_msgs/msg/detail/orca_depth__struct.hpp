// generated from rosidl_generator_cpp/resource/idl__struct.hpp.em
// with input from orca_msgs:msg/OrcaDepth.idl
// generated code does not contain a copyright notice

#ifndef ORCA_MSGS__MSG__DETAIL__ORCA_DEPTH__STRUCT_HPP_
#define ORCA_MSGS__MSG__DETAIL__ORCA_DEPTH__STRUCT_HPP_

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rosidl_runtime_cpp/bounded_vector.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


#ifndef _WIN32
# define DEPRECATED__orca_msgs__msg__OrcaDepth __attribute__((deprecated))
#else
# define DEPRECATED__orca_msgs__msg__OrcaDepth __declspec(deprecated)
#endif

namespace orca_msgs
{

namespace msg
{

// message struct
template<class ContainerAllocator>
struct OrcaDepth_
{
  using Type = OrcaDepth_<ContainerAllocator>;

  explicit OrcaDepth_(rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->depth = 0.0f;
      this->pressure = 0.0f;
    }
  }

  explicit OrcaDepth_(const ContainerAllocator & _alloc, rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  {
    (void)_alloc;
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->depth = 0.0f;
      this->pressure = 0.0f;
    }
  }

  // field types and members
  using _depth_type =
    float;
  _depth_type depth;
  using _pressure_type =
    float;
  _pressure_type pressure;

  // setters for named parameter idiom
  Type & set__depth(
    const float & _arg)
  {
    this->depth = _arg;
    return *this;
  }
  Type & set__pressure(
    const float & _arg)
  {
    this->pressure = _arg;
    return *this;
  }

  // constant declarations

  // pointer types
  using RawPtr =
    orca_msgs::msg::OrcaDepth_<ContainerAllocator> *;
  using ConstRawPtr =
    const orca_msgs::msg::OrcaDepth_<ContainerAllocator> *;
  using SharedPtr =
    std::shared_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator>>;
  using ConstSharedPtr =
    std::shared_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator> const>;

  template<typename Deleter = std::default_delete<
      orca_msgs::msg::OrcaDepth_<ContainerAllocator>>>
  using UniquePtrWithDeleter =
    std::unique_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator>, Deleter>;

  using UniquePtr = UniquePtrWithDeleter<>;

  template<typename Deleter = std::default_delete<
      orca_msgs::msg::OrcaDepth_<ContainerAllocator>>>
  using ConstUniquePtrWithDeleter =
    std::unique_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator> const, Deleter>;
  using ConstUniquePtr = ConstUniquePtrWithDeleter<>;

  using WeakPtr =
    std::weak_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator>>;
  using ConstWeakPtr =
    std::weak_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator> const>;

  // pointer types similar to ROS 1, use SharedPtr / ConstSharedPtr instead
  // NOTE: Can't use 'using' here because GNU C++ can't parse attributes properly
  typedef DEPRECATED__orca_msgs__msg__OrcaDepth
    std::shared_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator>>
    Ptr;
  typedef DEPRECATED__orca_msgs__msg__OrcaDepth
    std::shared_ptr<orca_msgs::msg::OrcaDepth_<ContainerAllocator> const>
    ConstPtr;

  // comparison operators
  bool operator==(const OrcaDepth_ & other) const
  {
    if (this->depth != other.depth) {
      return false;
    }
    if (this->pressure != other.pressure) {
      return false;
    }
    return true;
  }
  bool operator!=(const OrcaDepth_ & other) const
  {
    return !this->operator==(other);
  }
};  // struct OrcaDepth_

// alias to use template instance with default allocator
using OrcaDepth =
  orca_msgs::msg::OrcaDepth_<std::allocator<void>>;

// constant definitions

}  // namespace msg

}  // namespace orca_msgs

#endif  // ORCA_MSGS__MSG__DETAIL__ORCA_DEPTH__STRUCT_HPP_
