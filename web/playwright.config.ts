import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',use:{baseURL:'http://127.0.0.1:5173',trace:'retain-on-failure'},workers:1,timeout:40000,reporter:'list'});