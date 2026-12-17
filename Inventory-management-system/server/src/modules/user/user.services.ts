import httpStatus from 'http-status';
import CustomError from '../../errors/customError';
import generateToken from '../../utils/generateToken';
import { IUser } from './user.interface';
import User from './user.model';
import verifyPassword from '../../utils/verifyPassword';
import bcrypt from 'bcrypt';
import hashPassword from '../../utils/hashPassword';

function withoutPassword<T extends { password: string }>(user: T): Partial<T> {
  const profile: Partial<T> = { ...user };
  delete profile.password;
  return profile;
}

class UserServices {
  private model = User;

  // get profile
  async getSelf(userId: string) {
    const user = await this.model.findById(userId);
    if (!user) return null;
    return withoutPassword(user);
  }
  // register new user
  async register(payload: IUser) {
    const user = await this.model.create({
      ...payload,
      role: payload.role || 'USER',
      status: payload.status || 'ACTIVE',
      password: await hashPassword(payload.password)
    });

    const token = generateToken({ _id: user._id, email: user.email });
    return { token };
  }

  // login existing user
  async login(payload: { email: string; password: string }) {
    const user = await this.model.findOne({ email: payload.email });

    if (user) {
      await verifyPassword(payload.password, user.password);

      const token = generateToken({ _id: user._id, email: user.email });
      return { token };
    } else {
      throw new CustomError(httpStatus.BAD_REQUEST, 'WrongCredentials');
    }
  }

  // update user profile
  async updateProfile(id: string, payload: Partial<IUser>) {
    const user = await this.model.findByIdAndUpdate(id, payload);
    if (!user) return null;
    return withoutPassword(user);
  }

  // change Password
  async changePassword(userId: string, payload: { oldPassword: string; newPassword: string }) {
    const user = await this.model.findById(userId);
    if (!user) throw new CustomError(httpStatus.NOT_FOUND, 'User not found');

    const matchedPassword = await bcrypt.compare(payload.oldPassword, user.password);

    if (!matchedPassword) {
      throw new CustomError(400, 'Old Password does not matched!');
    }

    const hashedPassword = await bcrypt.hash(payload.newPassword, 10);
    await this.model.findByIdAndUpdate(userId, { password: hashedPassword });
    return withoutPassword(user);
  }
}

const userServices = new UserServices();
export default userServices;
